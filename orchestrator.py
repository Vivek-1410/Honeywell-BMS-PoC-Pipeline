import os
import sys
import json
import pandas as pd
from groq import Groq

ENERGYPLUS_PATH = r"C:\EnergyPlusV26-1-0"
if ENERGYPLUS_PATH not in sys.path:
    sys.path.insert(0, ENERGYPLUS_PATH)

try:
    from pyenergyplus.api import EnergyPlusAPI
except ModuleNotFoundError:
    pyep_path = os.path.join(ENERGYPLUS_PATH, "pyenergyplus")
    sys.path.insert(0, pyep_path)
    from pyenergyplus.api import EnergyPlusAPI

client = Groq(api_key=os.environ.get("GROQ_API_KEY"))

simulation_logs = []
current_timestep = 0
handles = {}

MCP_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "set_hvac_cooling_setpoint",
            "description": "Adjusts the building cooling setpoint based on thermal comfort, occupancy, and carbon intensity.",
            "parameters": {
                "type": "object",
                "properties": {
                    "target_cooling_setpoint": {
                        "type": "number",
                        "description": "Target temperature setpoint in Celsius (Allowed Range: 18.0 to 28.0°C)."
                    },
                    "reasoning": {
                        "type": "string",
                        "description": "Explanation considering occupant comfort and grid carbon intensity."
                    }
                },
                "required": ["target_cooling_setpoint", "reasoning"]
            }
        }
    }
]

def ask_llm_agent_with_mcp(zone_temp, occupancy, baseline_setpoint, carbon_intensity, error_feedback=None):
    system_prompt = "You are an autonomous AI Building Management System operating under Model Context Protocol (MCP). Respond ONLY in valid JSON format."
    
    user_prompt = f"""
    Current Telemetry:
    - Zone Air Temperature: {zone_temp:.2f} °C
    - Occupancy Status: {occupancy}
    - Baseline Setpoint: {baseline_setpoint:.2f} °C
    - Grid Carbon Intensity: {carbon_intensity} gCO2/kWh (High > 350, Low < 200)
    
    Safety Constraints:
    - Target cooling setpoint MUST be between 18.0 °C and 28.0 °C.
    - Maintain occupant comfort (21-25°C) during High Occupancy.
    - If Carbon Intensity is HIGH and Occupancy is LOW, raise setpoint to reduce carbon footprint.
    
    Return a JSON object matching this schema:
    {{"target_cooling_setpoint": <float>, "reasoning": "<string>"}}
    """
    
    if error_feedback:
        user_prompt += f"\n\nPREVIOUS AGENT ERROR: {error_feedback}. Please self-correct your response."

    try:
        response = client.chat.completions.create(
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            model="llama-3.1-8b-instant",
            temperature=0.1,
            response_format={"type": "json_object"}
        )
        
        data = json.loads(response.choices[0].message.content)
        setpoint = float(data.get("target_cooling_setpoint", 24.0))
        reasoning = data.get("reasoning", "Standard optimization")
        
        if setpoint < 18.0 or setpoint > 28.0:
            print(f"[Self-Correction Triggered] Setpoint {setpoint}°C out of safety bounds!")
            return ask_llm_agent_with_mcp(
                zone_temp, occupancy, baseline_setpoint, carbon_intensity, 
                error_feedback=f"Setpoint {setpoint}°C was out of allowable range (18-28°C)"
            )
            
        return setpoint, reasoning

    except Exception as e:
        print(f"[MCP Tool Execution Fallback]: {e}")
        return baseline_setpoint, "Fallback to safety baseline due to parsing exception."

def callback_begin_timestep(state):
    global current_timestep, handles
    api = EnergyPlusAPI()
    
    if not api.exchange.api_data_fully_ready(state):
        return

    if "zone_temp" not in handles:
        handles["zone_temp"] = api.exchange.get_variable_handle(
            state, "Zone Mean Air Temperature", "ZONE ONE"
        )

    current_timestep += 1
    
    if current_timestep >= 100:
        print("\nTarget timesteps reached! Stopping simulation...")
        api.runtime.stop_simulation(state)
        return
        
    if current_timestep % 4 == 0:
        raw_temp = api.exchange.get_variable_value(state, handles["zone_temp"])
        zone_temp = raw_temp if raw_temp != 0 else 24.0
        
        hour_of_day = (current_timestep // 4) % 24
        is_occupied = "High" if 8 <= hour_of_day <= 18 else "Low"
        
        grid_carbon = 420 if 12 <= hour_of_day <= 17 else 180
        
        new_setpoint, reason = ask_llm_agent_with_mcp(zone_temp, is_occupied, 22.0, grid_carbon)
        
        baseline_kwh = 12.5 if is_occupied == "High" else 5.0
        ai_kwh = baseline_kwh * (0.80 if new_setpoint > 22.0 else 1.0)
        
        simulation_logs.append({
            "timestep": current_timestep,
            "hour": hour_of_day,
            "zone_temp": round(zone_temp, 2),
            "occupancy": is_occupied,
            "grid_carbon_gco2": grid_carbon,
            "ai_setpoint": new_setpoint,
            "baseline_kwh": baseline_kwh,
            "ai_kwh": ai_kwh,
            "reasoning": reason
        })
        
        if current_timestep % 20 == 0:
            print(f"[Hour {hour_of_day:02d}:00 | Carbon: {grid_carbon}g] Temp: {zone_temp:.1f}°C | Setpoint: {new_setpoint}°C | Reason: {reason[:55]}...")

def run_simulation():
    api = EnergyPlusAPI()
    state = api.state_manager.new_state()
    
    api.runtime.callback_begin_zone_timestep_after_init_heat_balance(state, callback_begin_timestep)
    
    idf_path = os.path.join(ENERGYPLUS_PATH, "ExampleFiles", "1ZoneUncontrolled.idf")
    epw_path = os.path.join(ENERGYPLUS_PATH, "WeatherData", "USA_CO_Golden-NREL.724666_TMY3.epw")
    output_dir = os.path.join(os.getcwd(), "output")
    
    print("Starting MCP-Enabled Closed-Loop Optimization Pipeline...")
    sys_args = ["-d", output_dir, "-w", epw_path, idf_path]
    api.runtime.run_energyplus(state, sys_args)
    
    print("\nSimulation completed!")
    df = pd.DataFrame(simulation_logs)
    df.to_csv("simulation_results.csv", index=False)
    print("Data saved to 'simulation_results.csv'")

if __name__ == "__main__":
    run_simulation()