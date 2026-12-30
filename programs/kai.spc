# The clock of cyanobacteria. Three proteins, KaiA, KaiB and KaiC, keep time for days in a test
# tube. KaiC gains and loses phosphate at two sites, t and s, in a fixed order: neither, t, both, s,
# and neither again.
#
# KaiA drives it forwards by giving KaiC fresh ATP. Late in the cycle, when only s has a phosphate,
# KaiB traps KaiA on KaiC. That holds back the KaiC which is behind until the rest have finished,
# so they all start again together.
#
# kaiC(t, s, atp, trap): the first three are springs, energy(1) with a phosphate and energy(0)
# without. For atp these are ATP and ADP. trap is free() or trapped(kaiB(), kaiA()). A kaiA() stands
# for two joined together, as they are in life. A loose energy(1) is ATP in the water.

# KaiC works in rings, where each one acts on its neighbour. A phosphate goes from ATP to a site, and
# may go back from the site to ADP, so neither costs anything. What costs is burning ATP.
enzyme kaiC(own_t, own_s, own_atp, own_trap):
  consume  kaiC(energy(t), energy(s), energy(atp), trap)

  # What was trapped goes free once the neighbour is past the last step.
  when     trap == trapped(kaiB(), kaiA()) and not (not t and s)
  emit     kaiC(energy(t), energy(s), energy(atp), free())  kaiB()  kaiA()

  # neither -> t -> both -> s -> neither
  when     not t and not s and atp and chance($none_to_t, 1000000)
  emit     kaiC(energy(1), energy(0), energy(0), trap)
  when     t and not s and atp and chance($t_to_both, 1000000)
  emit     kaiC(energy(1), energy(1), energy(0), trap)
  when     t and s and not atp and chance($both_to_s, 1000000)
  emit     kaiC(energy(0), energy(1), energy(1), trap)
  when     not t and s and not atp and chance($s_to_none, 1000000)
  emit     kaiC(energy(0), energy(0), energy(1), trap)

  # The same steps backwards. With ATP already there, a phosphate that comes off is lost.
  when     t and not s and not atp and chance($t_to_none, 1000000)
  emit     kaiC(energy(0), energy(0), energy(1), trap)
  when     t and not s and atp and chance($t_to_none_atp, 1000000)
  emit     kaiC(energy(0), energy(0), energy(1), trap)
  when     t and s and atp and chance($both_to_t, 1000000)
  emit     kaiC(energy(1), energy(0), energy(1), trap)
  when     not t and s and atp and chance($s_to_both, 1000000)
  emit     kaiC(energy(1), energy(1), energy(0), trap)
  when     not t and not s and atp and chance($none_to_s, 1000000)
  emit     kaiC(energy(0), energy(1), energy(0), trap)

  # The neighbour burns its ATP.
  when     atp and chance($burn, 1000000)
  emit     kaiC(energy(t), energy(s), energy(0), trap)

# KaiA makes KaiC swap what it holds for ATP or ADP from the water, whichever comes.
enzyme kaiA():
  consume  kaiC(t, s, energy(old), trap)  energy(new)
  when     old != new and chance($swap, 1000000)
  emit     kaiC(t, s, energy(new), trap)  energy(old)

# KaiB traps KaiA on a KaiC at the last step. An enzyme cannot use itself up, so another KaiB goes in.
enzyme kaiB():
  consume  kaiC(energy(0), energy(1), atp, free())  kaiB()  kaiA()
  emit     kaiC(energy(0), energy(1), atp, trapped(kaiB(), kaiA()))
