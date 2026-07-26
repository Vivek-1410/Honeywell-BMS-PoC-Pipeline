import sys

ENERGYPLUS_PATH = r"C:\EnergyPlusV26-1-0" 

sys.path.insert(0, ENERGYPLUS_PATH)

try:
    from pyenergyplus.api import EnergyPlusAPI
    api = EnergyPlusAPI()
    print("\nSuccess! PyEnergyPlus imported successfully.")
    print(f"EnergyPlus Version: {api.functional.ep_version()}\n")
except ModuleNotFoundError:
    print("\n Failed to find PyEnergyPlus. Check your ENERGYPLUS_PATH variable.\n")
except Exception as e:
    print(f"\n An error occurred: {e}\n")
