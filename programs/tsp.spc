# Travelling salesman: the shortest round trip that visits every city once, for up to 63 cities.
#   path(visited, first, length, last, earlier...)   an unfinished trip, latest stop first
#   tour(length, last, earlier...)                   a finished one, including the way home
#   distance(from, to, length)                       needed in both directions
# Cities are the bits 1, 2, 4, ... and `visited` is the sum of those visited.
# Start with one path per city, such as path(4, 4, 0, 4).
# $all_cities is the sum of every city: 15 for four cities, 31 for five.

# Extend a path by one city it hasn't visited.
enzyme extend():
  consume  path(visited, first, length, last, earlier...)
  keep     distance(last, city, extra)
  when     visited & city == 0
  emit     path(visited | city, first, length + extra, city, last, earlier...)

# Once every city is visited, go home.
enzyme close():
  consume  path($all_cities, first, length, last, earlier...)
  keep     distance(last, first, extra)
  emit     tour(length + extra, last, earlier...)

# Of two tours, destroy the longer.
enzyme refine():
  keep     tour(short, ...)
  consume  tour(long, ...)
  when     short < long
