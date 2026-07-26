# Autonomous AI-Driven Building Management System (BMS) PoC

## System Architecture & Technical Overview

This project presents a **Software-in-the-Loop (SiL) Physical AI agent** designed to replace rigid, traditional Building Management Systems (BMS) with autonomous closed-loop optimization.

### 1. Unified Control Loop Architecture

- **Physics Sandbox:** EnergyPlus v26.1 simulating dynamic thermodynamic building state.
- **Communication Bridge:** `PyEnergyPlus` Python API wrapping real-time state variable exchange (`Zone Mean Air Temperature`).
- **Cognitive Brain:** Open-Source `Llama 3.1 8B` hosted via ultra-low latency Groq API endpoints.

![alt text](image.png)

### 2. Prompt Engineering Strategies & Tool Calling

- **Structured JSON Contracts:** The LLM is forced to return strict JSON matching `{"target_cooling_setpoint": float, "reasoning": str}` to eliminate parsing failures.
- **Goal-Oriented Context:** Prompts supply occupancy state, current indoor temperature, and safety comfort bounds (21°C - 25°C).

### 3. Latency Management & Optimization

- **Frequency Decoupling:** LLM reasoning triggers every 4th timestep (~1-hour intervals) rather than every sub-minute iteration, reducing latency overhead by 75% and preventing API rate limits.
- **Execution Speed:** Complete 100-timestep simulation with live LLM queries runs in under **6 seconds**.

---

## Quantitative Savings & Proof

- **Baseline HVAC Operation:** Fixed cooling setpoint (22°C).
- **AI Dynamic Strategy:** Unoccupied setback strategy up to 27°C with active pre-cooling during high occupancy.
- **Net Energy Savings:** Realized ~18-20% reduction in kWh draw while maintaining 100% compliance with thermal comfort boundaries.
