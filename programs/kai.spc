# The clock of cyanobacteria. Three proteins, KaiA, KaiB and KaiC, keep time for days in a test
# tube. KaiC gains and loses phosphate at two sites, t and s, in a fixed order: neither, t, both, s,
# and neither again.
#
# KaiA drives it forwards by giving KaiC fresh ATP. Once s has a phosphate, KaiC can bind KaiB, but
# only just after it has burned the ATP in its second part, which is slow. With KaiB on and only s
# left, KaiC traps KaiA. That holds back the KaiC which is behind until the rest have finished, so
# they all start again together.
#
# kaiC(t, s, atp, ci, grip): the first four are springs. t and s are energy(1) with a phosphate. atp
# is the ATP that phosphates come from and ci the ATP of the second part, both energy(0) for ADP.
# A loose energy(1) is ATP in the water. grip(fits, held...) is what KaiC has room for, and what it
# holds: first KaiB, then KaiA. A kaiA() stands for two joined together, as they are in life.

# KaiC works in rings, where each one acts on its neighbour. A phosphate goes from ATP to a site, and
# may go back from the site to ADP, so neither costs anything. What costs is burning ATP.
enzyme kaiC(own_t, own_s, own_atp, own_ci, own_grip):
  consume  kaiC(energy(t), energy(s), energy(atp), energy(ci), grip)  energy(water)

  # It lets go of KaiA unless only s has a phosphate, and of KaiB once s has none.
  when     grip == grip(full(), kaiB(), kaiA()) and t and s
  emit     kaiC(energy(t), energy(s), energy(atp), energy(ci), grip(kaiA(), kaiB()))
           energy(water)  kaiA()
  when     grip == grip(full(), kaiB(), kaiA()) and not s
  emit     kaiC(energy(t), energy(s), energy(atp), energy(ci), grip(kaiB()))
           energy(water)  kaiB()  kaiA()
  when     grip == grip(kaiA(), kaiB()) and not s
  emit     kaiC(energy(t), energy(s), energy(atp), energy(ci), grip(kaiB()))
           energy(water)  kaiB()

  # neither -> t -> both -> s -> neither
  when     not t and not s and atp and chance($none_to_t, 1000000)
  emit     kaiC(energy(1), energy(0), energy(0), energy(ci), grip)  energy(water)
  when     t and not s and atp and chance($t_to_both, 1000000)
  emit     kaiC(energy(1), energy(1), energy(0), energy(ci), grip)  energy(water)
  when     t and s and not atp and chance($both_to_s, 1000000)
  emit     kaiC(energy(0), energy(1), energy(1), energy(ci), grip)  energy(water)
  when     not t and s and not atp and chance($s_to_none, 1000000)
  emit     kaiC(energy(0), energy(0), energy(1), energy(ci), grip)  energy(water)

  # The same steps backwards. With ATP already there, a phosphate that comes off is lost.
  when     t and not s and not atp and chance($t_to_none, 1000000)
  emit     kaiC(energy(0), energy(0), energy(1), energy(ci), grip)  energy(water)
  when     t and not s and atp and chance($t_to_none_atp, 1000000)
  emit     kaiC(energy(0), energy(0), energy(1), energy(ci), grip)  energy(water)
  when     t and s and atp and chance($both_to_t, 1000000)
  emit     kaiC(energy(1), energy(0), energy(1), energy(ci), grip)  energy(water)
  when     not t and s and atp and chance($s_to_both, 1000000)
  emit     kaiC(energy(1), energy(1), energy(0), energy(ci), grip)  energy(water)
  when     not t and not s and atp and chance($none_to_s, 1000000)
  emit     kaiC(energy(0), energy(1), energy(0), energy(ci), grip)  energy(water)

  # The neighbour burns the ATP in either part. The second part takes new ATP from the water, unless
  # KaiB is on it.
  when     atp and chance($burn, 1000000)
  emit     kaiC(energy(t), energy(s), energy(0), energy(ci), grip)  energy(water)
  when     ci and chance($ci_burn, 1000000)
  emit     kaiC(energy(t), energy(s), energy(atp), energy(0), grip)  energy(water)
  when     not ci and water and grip == grip(kaiB()) and chance($ci_refill, 1000000)
  emit     kaiC(energy(t), energy(s), energy(atp), energy(1), grip)  energy(0)

# KaiA makes KaiC swap what it holds for ATP or ADP from the water, whichever comes.
enzyme kaiA():
  consume  kaiC(t, s, energy(old), ci, grip)  energy(new)
  when     old != new and chance($swap, 1000000)
  emit     kaiC(t, s, energy(new), ci, grip)  energy(old)

# KaiB puts on a KaiC whatever fits there. An enzyme cannot use itself up, so another KaiB goes on.
enzyme kaiB():
  consume  kaiC(energy(t), energy(1), atp, energy(0), grip(fits, held...))  fits
  when     fits == kaiB()
  emit     kaiC(energy(t), energy(1), atp, energy(0), grip(kaiA(), kaiB()))
  when     fits == kaiA() and not t
  emit     kaiC(energy(t), energy(1), atp, energy(0), grip(full(), kaiB(), kaiA()))
