# Wolves eat sheep, sheep eat grass. Every particle carries its energy: wolf(20), sheep(4),
# grass(30). `_dmr` is the daily metabolic rate, the energy spent per action.

# --- grass

enzyme grass_grows:
  IF( AND( MATCH(grass(int)) LT(GETCHILD($1 0) $edible_grass_level) )
    COMPLEX(
      PRINT(grass-growing)
      EMIT( grass( ADD(GETCHILD($1 0) 1) ) )
      DENATURE($1) ) )

# --- sheep

enzyme sheep_graze:
  IF( AND( MATCH(sheep(int)) MATCH(grass(int))
           NOT( LT(GETCHILD($2 0) $edible_grass_level) ) )
    COMPLEX(
      PRINT(sheep-graze)
      EMIT( sheep( ADD(GETCHILD($1 0) SUBTRACT($food_value_of_grass $sheep_dmr)) ) )
      EMIT( grass( SUBTRACT(GETCHILD($2 0) $food_value_of_grass) ) )
      DENATURE($1)
      DENATURE($2) ) )

enzyme sheep_reproduce:
  IF( AND( MATCH(sheep(int)) MATCH(sheep(int))
           GT( GETCHILD($1 0) SHIFTR($initial_sheep_energy 1) )
           GT( GETCHILD($2 0) SHIFTR($initial_sheep_energy 1) )
           CHANCE($reproduction_chance_sheep 100) )
    COMPLEX(
      PRINT(sheep-reproduce)
      EMIT( sheep($initial_sheep_energy) )
      EMIT( sheep( SUBTRACT(GETCHILD($1 0) SHIFTR($initial_sheep_energy 1) $sheep_dmr) ) )
      EMIT( sheep( SUBTRACT(GETCHILD($2 0) SHIFTR($initial_sheep_energy 1) $sheep_dmr) ) )
      DENATURE($1)
      DENATURE($2) ) )

enzyme sheep_die:
  IF( AND( MATCH(sheep(int)) LT(GETCHILD($1 0) 1) )
    COMPLEX(
      PRINT(sheep-dies)
      DENATURE($1) ) )

enzyme sheep_live:
  IF( MATCH(sheep(int))
    COMPLEX(
      PRINT(sheep-lives)
      EMIT( sheep( SUBTRACT(GETCHILD($1 0) $sheep_dmr) ) )
      DENATURE($1) ) )

# --- wolves

enzyme wolf_prey:
  IF( AND( MATCH(wolf(int)) MATCH(sheep(int)) CHANCE($hunting_chance_wolf 100) )
    COMPLEX(
      PRINT(wolf-preys)
      EMIT( wolf( ADD(GETCHILD($1 0) SUBTRACT($food_value_of_sheep $wolf_dmr)) ) )
      DENATURE($1)
      DENATURE($2) ) )

enzyme wolf_reproduce:
  IF( AND( MATCH(wolf(int)) MATCH(wolf(int))
           GT( GETCHILD($1 0) SHIFTR($initial_wolf_energy 1) )
           GT( GETCHILD($2 0) SHIFTR($initial_wolf_energy 1) )
           CHANCE($reproduction_chance_wolf 100) )
    COMPLEX(
      PRINT(wolf-reproduce)
      EMIT( wolf($initial_wolf_energy) )
      EMIT( wolf( SUBTRACT(GETCHILD($1 0) SHIFTR($initial_wolf_energy 1) $wolf_dmr) ) )
      EMIT( wolf( SUBTRACT(GETCHILD($2 0) SHIFTR($initial_wolf_energy 1) $wolf_dmr) ) )
      DENATURE($1)
      DENATURE($2) ) )

enzyme wolf_die:
  IF( AND( MATCH(wolf(int)) LT(GETCHILD($1 0) 1) )
    COMPLEX(
      PRINT(wolf-dies)
      DENATURE($1) ) )

enzyme wolf_live:
  IF( MATCH(wolf(int))
    COMPLEX(
      PRINT(wolf-lives)
      EMIT( wolf( SUBTRACT(GETCHILD($1 0) $wolf_dmr) ) )
      DENATURE($1) ) )
