# Deliberately broken lock order: cpu0 takes rq_lock->heap_lock, cpu1 takes heap_lock->rq_lock
model locks broken-lock-order
thread cpu0 lock rq_lock
thread cpu0 lock heap_lock
thread cpu0 unlock heap_lock
thread cpu0 unlock rq_lock
thread cpu1 lock heap_lock
thread cpu1 lock rq_lock
thread cpu1 unlock rq_lock
thread cpu1 unlock heap_lock
