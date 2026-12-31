# Corrected kernel lock order: rq_lock -> heap_lock -> pmm_lock
model locks good-locks
thread cpu0 lock rq_lock
thread cpu0 enter_cs runqueue
thread cpu0 lock heap_lock
thread cpu0 enter_cs heap
thread cpu0 exit_cs heap
thread cpu0 unlock heap_lock
thread cpu0 exit_cs runqueue
thread cpu0 unlock rq_lock
thread cpu1 lock rq_lock
thread cpu1 enter_cs runqueue
thread cpu1 lock heap_lock
thread cpu1 enter_cs heap
thread cpu1 exit_cs heap
thread cpu1 unlock heap_lock
thread cpu1 exit_cs runqueue
thread cpu1 unlock rq_lock
