# Deliberately broken mutual exclusion: cpu0 and cpu1 enter runqueue without a shared lock
model locks broken-mutex
thread cpu0 lock rq_lock
thread cpu0 enter_cs runqueue
thread cpu0 exit_cs runqueue
thread cpu0 unlock rq_lock
thread cpu1 lock heap_lock
thread cpu1 enter_cs runqueue
thread cpu1 exit_cs runqueue
thread cpu1 unlock heap_lock
