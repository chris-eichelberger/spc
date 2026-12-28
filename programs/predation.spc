# Wolves eat sheep, and sheep eat grass, as in the reactions that Lotka first wrote:
#   grass + sheep -> 2 sheep
#   sheep + wolf  -> 2 wolves, or 1 wolf and the remains of the sheep
#   wolf          -> remains
# Remains are soil, where grass grows again, so mass balances without spare parts. Energy goes one
# way: light winds free springs, 3 units turn soil into grass, a sheep holds 2 and a wolf 1. The
# rest is lost as heat. How many there are of each enzyme sets how fast its reaction goes.

enzyme grass_grows():
  consume  soil(energy(e))  energy(1)
  when     e < 2
  emit     soil(energy(e + 1))  energy(0)
  when     e == 2
  emit     grass(energy(3))  energy(0)

enzyme sheep_breeds():
  consume  sheep(energy(2))  grass(energy(3))
  emit     sheep(energy(2))  sheep(energy(2))

enzyme wolf_hunts():
  consume  wolf(energy(1))  sheep(energy(2))
  when     chance($breeding_chance_wolf, 100)
  emit     wolf(energy(1))  wolf(energy(1))
  when     1  # otherwise
  emit     wolf(energy(1))  soil(energy(0))

enzyme wolf_dies():
  consume  wolf(energy(1))
  emit     soil(energy(0))
