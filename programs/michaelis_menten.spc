# An enzyme that stays with its substrate until it reacts or lets go, as real ones do.
#   E + S <-> ES -> E + P
# In V places, for chances b (bind), c (react) and u (release), and r = c + (1 - c) * u:
#   speed = c * E * S / (K + S),  with K = r * V / b  and S the substrate that is free.
# That holds while S is well below V, so that an enzyme rarely meets two substrates at once.

enzyme convert():
  consume  substrate()
  when     chance($bind, 1000)
  hold
  when     chance($react, 1000)
  emit     product()
  when     chance($release, 1000)
  release
