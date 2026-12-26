# An oscillator, one integration step per reaction.
#   oscillator(time, x, v)   position and velocity, both centred on 0
# The equations are the 2009 ones with their offsets removed (x was centred on 50, v on 1000):
#   x' = x + w * (v/2 - x*|x|/50)      w = $omega_numerator / $omega_denominator
#   v' = v - x*|x|/25
# The original run starts at oscillator(0, -50, 0).

enzyme update():
  consume  oscillator(time, x, v)
  emit     oscillator(
             time + 1,
             x + $omega_numerator * (25 * v - x * abs(x)) / (50 * $omega_denominator),
             v - x * abs(x) / 25)
