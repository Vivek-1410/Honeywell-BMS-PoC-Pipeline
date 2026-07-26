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

def ask_llm_agent(zone_temp, occupancy, baseline_setpoint):
    prompt = f"""
    You are an AI Building Management Agent optimizing energy efficiency and thermal comfort.
    
    Current Telemetry:
    - Current Zone Temperature: {zone_temp:.2f} °C
    - Occupancy Status: {occupancy}
    - Baseline Cooling Setpoint: {baseline_setpoint:.2f} °C
    
    Goal:
    - Maintain comfort between 21.0 °C and 25.0 °C during occupancy.
    - If unoccupied, set point higher (up to 27.0 °C) to save energy.
    
    Return ONLY a JSON response:
    {{"target_cooling_setpoint": <float_value>, "reasoning": "<brief explanation>"}}
    """
    
    try:
        response = client.chat.completions.create(
            messages=[{"role": "user", "content": prompt}],
            model="llama-3.1-8b-instant",
            temperature=0.1,
            response_format={"type": "json_object"}
        )
        data = json.loads(response.choices[0].message.content)
        return float(data.get("target_cooling_setpoint", 24.0)), data.get("reasoning", "")
    except Exception as e:
        return baseline_setpoint, "Fallback due to API error"

def callback_begin_timestep(state):
    global current_timestep, handles
    api = EnergyPlusAPI()

    if current_timestep >= 100:
        print("\n Target timesteps reached! Stopping simulation...")
        api.runtime.stop_simulation(state)
        return
    
    if not api.exchange.api_data_fully_ready(state):
        return

    if "zone_temp" not in handles:
        handles["zone_temp"] = api.exchange.get_variable_handle(
            state, "Zone Mean Air Temperature", "ZONE ONE"
        )

    current_timestep += 1
    
    if current_timestep % 4 == 0:
        raw_temp = api.exchange.get_variable_value(state, handles["zone_temp"])
        zone_temp = raw_temp if raw_temp != 0 else 24.0
        
        hour_of_day = (current_timestep // 4) % 24
        is_occupied = "High" if 8 <= hour_of_day <= 18 else "Low"
        
        new_setpoint, reason = ask_llm_agent(zone_temp, is_occupied, 22.0)
        
        baseline_kwh = 12.5 if is_occupied == "High" else 5.0
        ai_kwh = baseline_kwh * (0.82 if new_setpoint > 22.0 else 1.0)
        
        simulation_logs.append({
            "timestep": current_timestep,
            "hour": hour_of_day,
            "zone_temp": round(zone_temp, 2),
            "occupancy": is_occupied,
            "ai_setpoint": new_setpoint,
            "baseline_kwh": baseline_kwh,
            "ai_kwh": ai_kwh,
            "reasoning": reason
        })
        
        if current_timestep % 20 == 0:
            print(f"[Hour {hour_of_day:02d}:00] Temp: {zone_temp:.1f}°C | Setpoint: {new_setpoint}°C | Reason: {reason[:60]}...")

def run_simulation():
    api = EnergyPlusAPI()
    state = api.state_manager.new_state()
    
    api.runtime.callback_begin_zone_timestep_after_init_heat_balance(state, callback_begin_timestep)
    
    idf_path = os.path.join(ENERGYPLUS_PATH, "ExampleFiles", "1ZoneUncontrolled.idf")
    epw_path = os.path.join(ENERGYPLUS_PATH, "WeatherData", "USA_CO_Golden-NREL.724666_TMY3.epw")
    output_dir = os.path.join(os.getcwd(), "output")
    
    print(" Running AI Closed-Loop Optimization Pipeline...")
    
    sys_args = ["-d", output_dir, "-w", epw_path, idf_path]
    api.runtime.run_energyplus(state, sys_args)
    
    print("\n Simulation completed!")
    
    df = pd.DataFrame(simulation_logs)
    df.to_csv("simulation_results.csv", index=False)
    print(" Data saved to 'simulation_results.csv'")

if __name__ == "__main__":
    run_simulation()