# Wolves eat sheep, and sheep eat grass. Each holds its energy in a spring: wolf(energy(20)),
# sheep(energy(30)), grass(energy(30)). Light winds free springs, energy(0), to energy(1), and only
# grass can use those. `_dmr` is the daily metabolic rate, the energy lost as heat in each action.

# --- grass

enzyme grass_grows():
  consume  grass(energy(e))  energy(1)
  when     e < $edible_grass_level
  emit     grass(energy(e + 1))  energy(0)

# --- sheep

enzyme sheep_graze():
  consume  sheep(energy(e))  grass(energy(food))
  when     food >= $edible_grass_level
  emit     sheep(energy(e + $food_value_of_grass - $sheep_dmr))
           grass(energy(food - $food_value_of_grass))

enzyme sheep_reproduce():
  consume  sheep(energy(e1))  sheep(energy(e2))
  when     e1 > $initial_sheep_energy / 2 and e2 > $initial_sheep_energy / 2
             and chance($reproduction_chance_sheep, 100)
  emit     sheep(energy($initial_sheep_energy))
           sheep(energy(e1 - $initial_sheep_energy / 2 - $sheep_dmr))
           sheep(energy(e2 - $initial_sheep_energy / 2 - $sheep_dmr))

enzyme sheep_die():
  consume  sheep(energy(0))

enzyme sheep_live():
  consume  sheep(energy(e))
  when     e >= 1
  emit     sheep(energy(e - $sheep_dmr))

# --- wolves

enzyme wolf_prey():
  consume  wolf(energy(e))  sheep(energy(food))
  when     chance($hunting_chance_wolf, 100)
  emit     wolf(energy(e + food - $wolf_dmr))

enzyme wolf_reproduce():
  consume  wolf(energy(e1))  wolf(energy(e2))
  when     e1 > $initial_wolf_energy / 2 and e2 > $initial_wolf_energy / 2
             and chance($reproduction_chance_wolf, 100)
  emit     wolf(energy($initial_wolf_energy))
           wolf(energy(e1 - $initial_wolf_energy / 2 - $wolf_dmr))
           wolf(energy(e2 - $initial_wolf_energy / 2 - $wolf_dmr))

enzyme wolf_die():
  consume  wolf(energy(0))

enzyme wolf_live():
  consume  wolf(energy(e))
  when     e >= 1
  emit     wolf(energy(e - $wolf_dmr))
