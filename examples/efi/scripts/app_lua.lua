-- app_lua.lua (linux-apps-0260): deterministic Lua 5.4.7 test for Incudela's Linux compat sandbox.
-- Exercises loops, pattern matching, coroutines, libm.so.6 (math.sqrt), granted file read,
-- and an ungranted file open (/efi/incudela/bin/cat -> EACCES).
local sum = 0
for i = 1, 100 do sum = sum + i end
local s = string.gsub("incudela-lua-5.4", "%-(%a+)%-", function(w) return ":" .. string.upper(w) .. ":" end)
local co = coroutine.create(function(x) coroutine.yield(x * 2); return x * 3 end)
local _, v1 = coroutine.resume(co, 7)
local _, v2 = coroutine.resume(co)
local sq = math.floor(math.sqrt(144) + 0.5)
local doc = arg[1] or "/efi/incudela/docs/hello.sh"
local f = assert(io.open(doc, "r"))
local first = f:read("*l")
f:close()
local deny_path = arg[2] or "/efi/incudela/bin/cat"
local nf, err = io.open(deny_path, "r")
local deny = (nf == nil and err ~= nil) and "ok" or "FAIL"
if nf then nf:close() end
local ok_line = (first and string.find(first, "Forge", 1, true) ~= nil) and "ok" or "FAIL"
print(string.format("lua-app: sum=%d str=%s co=%d,%d sqrt=%d doc=%s deny=%s", sum, s, v1, v2, sq, ok_line, deny))
