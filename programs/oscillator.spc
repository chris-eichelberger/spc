# A simple harmonic oscillator, one time step per reaction.
#   oscillator(time, x, v)   displacement, and velocity scaled to the same units
# With w = $w_numerator / $w_denominator, each step is
#   v' = v - w * x
#   x' = x + w * v'
# Using the new velocity for x keeps the swing from growing or shrinking, even with the rounding of
# whole numbers. One full swing takes about 2 * pi / w steps.

enzyme step():
  consume  oscillator(time, x, v)
  emit     oscillator(
             time + 1,
             x + $w_numerator * (v - $w_numerator * x / $w_denominator) / $w_denominator,
             v - $w_numerator * x / $w_denominator)
