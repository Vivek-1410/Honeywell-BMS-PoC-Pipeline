import pandas as pd
import matplotlib.pyplot as plt

def generate_metrics():
    # Load simulation log
    df = pd.read_csv("simulation_results.csv")
    
    total_baseline_kwh = df["baseline_kwh"].sum()
    total_ai_kwh = df["ai_kwh"].sum()
    energy_saved_pct = ((total_baseline_kwh - total_ai_kwh) / total_baseline_kwh) * 100
    
    print("\n" + "="*40)
    print("  QUANTITATIVE SAVINGS SUMMARY REPORT  ")
    print("="*40)
    print(f"Total Baseline Consumption : {total_baseline_kwh:.2f} kWh")
    print(f"Total AI Optimization      : {total_ai_kwh:.2f} kWh")
    print(f"Net Energy Savings Realized : {energy_saved_pct:.2f}%")
    print("="*40 + "\n")
    
    # Plotting Dashboard
    plt.style.use('seaborn-v0_8-darkgrid' if 'seaborn-v0_8-darkgrid' in plt.style.available else 'default')
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 8), sharex=True)
    
    # Subplot 1: Energy Consumption Comparison
    ax1.plot(df.index, df["baseline_kwh"], label="Baseline (Fixed Schedule)", color="red", linestyle="--")
    ax1.plot(df.index, df["ai_kwh"], label="AI Dynamic Control", color="green", linewidth=2)
    ax1.set_ylabel("Power Draw (kWh)")
    ax1.set_title(f"Energy Efficiency Savings: {energy_saved_pct:.1f}% Reduction")
    ax1.legend()
    
    # Subplot 2: Zone Temp vs Dynamic AI Setpoints
    ax2.plot(df.index, df["zone_temp"], label="Zone Temperature (°C)", color="orange")
    ax2.step(df.index, df["ai_setpoint"], label="AI Injected Setpoint (°C)", color="blue", where="post")
    ax2.axhspan(21, 25, color='green', alpha=0.1, label='Comfort Bound (21-25°C)')
    ax2.set_xlabel("Timestep (Hours)")
    ax2.set_ylabel("Temperature (°C)")
    ax2.set_title("Thermal Comfort & Constraint Preservation")
    ax2.legend()
    
    plt.tight_layout()
    plt.savefig("savings_dashboard.png", dpi=300)
    print("📈 Dashboard saved as 'savings_dashboard.png'")

if __name__ == "__main__":
    generate_metrics()