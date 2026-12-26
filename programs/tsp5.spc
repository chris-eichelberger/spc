# Travelling salesman, 5 cities: a shortest path visiting every city once.
#   tour(count used length stop1 ... stop5)
#   distance(from to length)
# Cities are the bits 1, 2, 4, ...; `used` is the set of cities visited. Unfilled stops are 0,
# so a seed tour looks like tour(1 4 0 4 0 0 0 0).

# Extend a partial tour by one unvisited city.
enzyme build:
  IF( AND( MATCH(tour(int int int int int int int int))
           MATCH(distance( GETCHILD($1 ADD(GETCHILD($1 0) 2)) int int ))   # from the last stop
           NOT( AND( GETCHILD($1 1) GETCHILD($2 1) ) ) )                   # not visited yet
    COMPLEX(
      EMIT( tour(
        ADD(GETCHILD($1 0) 1)
        OR(GETCHILD($1 1) GETCHILD($2 1))
        ADD(GETCHILD($1 2) GETCHILD($2 2))
        GETCHILD($1 3)
        IF( EQUAL(GETCHILD($1 0) 1) GETCHILD($2 1) GETCHILD($1 4) )   # stop 2
        IF( EQUAL(GETCHILD($1 0) 2) GETCHILD($2 1) GETCHILD($1 5) )   # stop 3
        IF( EQUAL(GETCHILD($1 0) 3) GETCHILD($2 1) GETCHILD($1 6) )   # stop 4
        IF( EQUAL(GETCHILD($1 0) 4) GETCHILD($2 1) GETCHILD($1 7) )   # stop 5
      ) )
      DENATURE($1) ) )

# Of two complete tours, destroy the longer.
enzyme refine:
  IF( AND( MATCH(tour(5 31 int int int int int int))
           MATCH(tour(5 31 int int int int int int))
           LT( GETCHILD($1 2) GETCHILD($2 2) ) )
    DENATURE($2) )
