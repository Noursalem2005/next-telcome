def decide_action(leaf_color, soil_moisture, temperature, spots, plant_age):
    actions=[]
    if leaf_color =="yallow" and soil_moisture=="dry" and temperature >35:
        actions.append("Over-irrigation")
    if plant_age>6:
        actions.append("Send fertilizer")
    if  spots=="true" :
        actions.append("Send pesticide")
    if  leaf_color =="yallow" and soil_moisture=="dry" and temperature >40 and  spots=="true":
        actions.append("Sending an agricultural engineer")
    return actions
print("=====Farm Inquiry System=====")
leaf_color=input("enter color").lower()
soil_moisture=input("enter soil_moisture")
temperature=int(input("enter temp"))
spots=input("enter spots").lower()
plant_age=int(input("enter plant age"))
rec_actions=decide_action(leaf_color, soil_moisture, temperature, spots, plant_age)
print(rec_actions)
