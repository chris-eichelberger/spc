# The simplest reaction: each enzyme turns one substrate into one product, at once.
#   E + S -> E + P
# This is not the Michaelis-Menten mechanism, where a bound pair takes time to react. See PLAN.md.

enzyme convert():
  consume  substrate()
  emit     product()
