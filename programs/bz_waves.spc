# Waves in the Belousov-Zhabotinsky reaction, when it is spread out and not stirred. See bz.spc for
# what each step does. Here each burst changes two cerium, as in the real reaction, so more bromide
# comes back. That leaves the mixture at rest until something sets it off. Then a burst sets off its
# neighbours, while the bromide it leaves behind stops it from turning back.
#
# The real reaction has no enzymes, so they should be spread evenly. That takes plenty of them, each
# with a small chance. With fewer, some places would lack a brake for a while and start waves.

enzyme start():
  consume  bromate()  bromide()
  when     chance(1, 600)
  emit     bromous_acid()  bromomalonate()

enzyme brake():
  consume  bromous_acid()  bromide()
  when     chance(1, 3)
  emit     bromomalonate()  bromomalonate()

enzyme burst():
  consume  bromate()  bromous_acid()  cerium(3)  cerium(3)
  when     chance(3, 10)
  emit     bromous_acid()  bromous_acid()  cerium(4)  cerium(4)

enzyme limit():
  consume  bromous_acid()  bromous_acid()
  when     chance(3, 100)
  emit     bromate()  bromomalonate()

enzyme reset():
  consume  cerium(4)  bromomalonate()
  when     chance(3, 40)
  emit     cerium(3)  bromide()

enzyme pump():
  consume  bromomalonate()
  when     chance(3, 100)
  emit     bromate()
