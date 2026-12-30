# Unknown op typo must fail instead of silently passing as a no-op
model locks broken_unknown_op
thread t0 lck rq_lock
thread t0 unlock rq_lock
