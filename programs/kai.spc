# The clock of cyanobacteria. Three proteins, KaiA, KaiB and KaiC, keep time for days in a test
# tube. KaiC gains and loses phosphate at two sites, t and s, in a fixed order: neither, t, both, s,
# and neither again.
#
# KaiA drives it forwards by giving KaiC fresh ATP. Late in the cycle, when only s has a phosphate,
# KaiB traps KaiA on KaiC. That holds back the KaiC which is behind until the rest have finished,
# so they all start again together.
#
# kaiC(t, s, atp, trap): the sites are 1 with a phosphate; atp is 0 once it is spent; and trap is
# free() or trapped(kaiB(), kaiA()). A kaiA() stands for two joined together, as they are in life.

# KaiC works in rings, where each one acts on its neighbour. With ATP it mostly adds phosphate, and
# without it takes phosphate away.
enzyme kaiC(own_t, own_s, atp, own_trap):
  consume  kaiC(t, s, fresh, trap)

  # What was trapped goes free once the neighbour is past the last step.
  when     trap == trapped(kaiB(), kaiA()) and not (not t and s)
  emit     kaiC(t, s, fresh, free())  kaiB()  kaiA()

  # neither -> t -> both -> s -> neither
  when     not t and not s and chance(atp * $none_to_t, 1000000)
  emit     kaiC(1, 0, fresh, trap)
  when     t and not s and chance(atp * $t_to_both, 1000000)
  emit     kaiC(1, 1, fresh, trap)
  when     t and s and chance((1 - atp) * $both_to_s, 1000000)
  emit     kaiC(0, 1, fresh, trap)
  when     not t and s and chance((1 - atp) * $s_to_none, 1000000)
  emit     kaiC(0, 0, fresh, trap)

  # The same steps backwards.
  when     t and not s and chance(atp * $t_to_none_atp + (1 - atp) * $t_to_none, 1000000)
  emit     kaiC(0, 0, fresh, trap)
  when     t and s and chance(atp * $both_to_t, 1000000)
  emit     kaiC(1, 0, fresh, trap)
  when     not t and s and chance(atp * $s_to_both, 1000000)
  emit     kaiC(1, 1, fresh, trap)
  when     not t and not s and chance(atp * $none_to_s, 1000000)
  emit     kaiC(0, 1, fresh, trap)

  # The neighbour's ATP is used up.
  when     fresh and chance($spend, 1000000)
  emit     kaiC(t, s, 0, trap)

# KaiA swaps spent ATP for fresh.
enzyme kaiA():
  consume  kaiC(t, s, fresh, trap)
  when     not fresh and chance($swap, 1000000)
  emit     kaiC(t, s, 1, trap)

# KaiB traps KaiA on a KaiC at the last step. An enzyme cannot use itself up, so another KaiB goes in.
enzyme kaiB():
  consume  kaiC(0, 1, fresh, free())  kaiB()  kaiA()
  emit     kaiC(0, 1, fresh, trapped(kaiB(), kaiA()))
