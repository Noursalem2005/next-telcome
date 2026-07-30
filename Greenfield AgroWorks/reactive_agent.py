
def analyze_crop_report(report):
    print("--- Reactive Agent Starting ---")
    
    # 1. Pure if/then decision loop based on hard-coded conditions
    if report['spots_present']:
        action = "Send Pesticide"
    elif report['soil_moisture'] == "low" and report['temperature'] > 35:
        action = "Increase Irrigation"
    elif report['leaf_color'] == "yellow" and report['soil_moisture'] == "normal":
        action = "Send Fertilizer"
    else:
        # Falls apart if conditions are mixed in unexpected ways
        action = "Send Agronomist"
        
    print(f"Decision: {action}")
    return action

# Test Input
farmer_report = {
    "leaf_color": "yellow",
    "soil_moisture": "low",
    "temperature": 38,
    "spots_present": True,
    "plant_age_days": 45
}

analyze_crop_report(farmer_report)
