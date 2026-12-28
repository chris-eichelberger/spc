# The simplest reaction: each enzyme turns one substrate into one product, at once.
#   E + S -> E + P
# This is not the Michaelis-Menten mechanism, where a bound pair takes time to react.
# For that, see michaelis_menten.spc.

enzyme convert():
  consume  substrate()
  emit     product()
