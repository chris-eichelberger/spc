# The Belousov-Zhabotinsky reaction: a mixture that changes colour again and again. These are the
# steps of its accepted explanation, in simplified form. How many there are of each enzyme sets how
# fast its step goes. The real reaction has no enzymes; here they stand for the reactions themselves.
#
# While there is bromide, it uses up the bromous acid. Once it runs out, bromous acid makes more of
# itself in a burst and turns cerium(3) into cerium(4), which is the change of colour. Cerium(4)
# then slowly releases bromide, which ends the burst and starts the wait for the next.
#
# Bromine and cerium are never made or lost. Left out: the other substances, which are plentiful.

# A slow supply of bromous acid, so that there is always some to start a burst.
enzyme start():
  consume  bromate()  bromide()
  emit     bromous_acid()  bromomalonate()

# Bromide holds back the burst.
enzyme brake():
  consume  bromous_acid()  bromide()
  emit     bromomalonate()  bromomalonate()

# The burst: each bromous acid becomes two.
enzyme burst():
  consume  bromate()  bromous_acid()  cerium(3)
  emit     bromous_acid()  bromous_acid()  cerium(4)

# Bromous acid also uses itself up, which limits the burst.
enzyme limit():
  consume  bromous_acid()  bromous_acid()
  emit     bromate()  bromomalonate()

# Cerium goes back to its first colour, and the bromide returns.
enzyme reset():
  consume  cerium(4)  bromomalonate()
  emit     cerium(3)  bromide()

# Stands for a pump that brings in fresh bromate and takes away what is spent. Without it, this is a
# closed beaker, which stops when its bromate runs out.
enzyme pump():
  consume  bromomalonate()
  emit     bromate()
