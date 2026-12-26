# Wolves eat sheep, and sheep eat grass. Every particle carries its energy: wolf(20), sheep(4),
# grass(30). `_dmr` is the daily metabolic rate, the energy spent per action.

# --- grass

enzyme grass_grows():
  consume  grass(energy)
  when     energy < $edible_grass_level
  emit     grass(energy + 1)

# --- sheep

enzyme sheep_graze():
  consume  sheep(energy)  grass(food)
  when     food >= $edible_grass_level
  emit     sheep(energy + $food_value_of_grass - $sheep_dmr)
           grass(food - $food_value_of_grass)

enzyme sheep_reproduce():
  consume  sheep(e1)  sheep(e2)
  when     e1 > $initial_sheep_energy / 2 and e2 > $initial_sheep_energy / 2
             and chance($reproduction_chance_sheep, 100)
  emit     sheep($initial_sheep_energy)
           sheep(e1 - $initial_sheep_energy / 2 - $sheep_dmr)
           sheep(e2 - $initial_sheep_energy / 2 - $sheep_dmr)

enzyme sheep_die():
  consume  sheep(energy)
  when     energy < 1

enzyme sheep_live():
  consume  sheep(energy)
  when     energy >= 1
  emit     sheep(energy - $sheep_dmr)

# --- wolves

enzyme wolf_prey():
  consume  wolf(energy)  sheep(_)
  when     chance($hunting_chance_wolf, 100)
  emit     wolf(energy + $food_value_of_sheep - $wolf_dmr)

enzyme wolf_reproduce():
  consume  wolf(e1)  wolf(e2)
  when     e1 > $initial_wolf_energy / 2 and e2 > $initial_wolf_energy / 2
             and chance($reproduction_chance_wolf, 100)
  emit     wolf($initial_wolf_energy)
           wolf(e1 - $initial_wolf_energy / 2 - $wolf_dmr)
           wolf(e2 - $initial_wolf_energy / 2 - $wolf_dmr)

enzyme wolf_die():
  consume  wolf(energy)
  when     energy < 1

enzyme wolf_live():
  consume  wolf(energy)
  when     energy >= 1
  emit     wolf(energy - $wolf_dmr)
