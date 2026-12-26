# Travelling salesman: a shortest path that visits every city once, for up to 63 cities.
#   tour(visited, length, last, earlier...)   stops are listed latest first
#   distance(from, to, length)
# Cities are the bits 1, 2, 4, ... and `visited` is the sum of those visited.
# Start with one tour per city, such as tour(4, 0, 4).
# $all_cities is the sum of every city: 15 for four cities, 31 for five.

# Extend a tour by one city it hasn't visited.
enzyme build():
  consume  tour(visited, length, last, earlier...)
  keep     distance(last, city, extra)
  when     visited & city == 0
  emit     tour(visited | city, length + extra, city, last, earlier...)

# Of two complete tours, destroy the longer.
enzyme refine():
  keep     tour($all_cities, short, ...)
  consume  tour($all_cities, long, ...)
  when     short < long
