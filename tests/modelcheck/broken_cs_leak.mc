# Missing exit_cs must fail as a critical-section leak
model locks broken_cs_leak
thread t0 lock rq_lock
thread t0 enter_cs runqueue
thread t0 unlock rq_lock
