-- Heal circle: a ring draws itself on the floor and crosses float out of it. Play it at the feet.
local Ground = require(script.Parent.Parent.Ground)

local view = { pitch = 35, box = { 0, 0, 400 }, studs = 8, mid = Vector3.new(-0.186, 0, 2.005) }
local map = Ground.map(view)
local white = Color3.new(1, 1, 1)
local rgb = Color3.fromRGB

local layers = {
	{ name = "drawn", tex = "heal_ring_in", book = 4, n = 1, life = 0.16, size = 4, orient = "flat", color = white },
	{ name = "ring", tex = "heal_ring", n = 1, delay = 0.16, life = 1.15, size = 4, orient = "flat", color = white, tr = { 0, 0, 0.65, 0, 1, 1 } },
}

local cream, warm, pink, lime = rgb(255, 238, 194), rgb(253, 250, 188), rgb(248, 214, 210), rgb(236, 244, 138)
-- x, y, width in picture pixels, colour
local function add(prefix: string, tex: string, filled: number, list)
	for i, s in list do
		local size = s[3] * map.perPixel / filled / 2
		table.insert(layers, {
			name = prefix .. i, tex = tex, n = 1, at = map.at(s[1], s[2]), color = s[4], z = 0.4,
			delay = (i % 5) * 0.035, life = 1.05, speed = 0.75, drag = 0.6,
			size = { 0, size, 0.72, size, 1, 0 },
		})
	end
end
add("cross", "plus", 0.68, {
	{ 140, 125, 25, cream }, { 117, 170, 34, warm }, { 222, 167, 27, cream }, { 227, 114, 14, pink },
	{ 275, 131, 12, pink }, { 279, 154, 16, cream }, { 238, 183, 27, cream }, { 194, 207, 37, cream },
	{ 260, 199, 14, cream }, { 249, 209, 12, warm }, { 279, 209, 20, warm }, { 264, 257, 20, cream },
	{ 256, 270, 22, cream }, { 250, 296, 20, cream }, { 123, 188, 18, cream },
})
add("mote", "mote", 0.42, {
	{ 156, 48, 11, lime }, { 186, 75, 8, lime }, { 176, 94, 9, lime }, { 164, 167, 17, lime }, { 214, 221, 10, lime },
})

return {
	name = "Heal",
	upright = true,
	layers = layers,
	lights = { { color = lime, brightness = 2.5, range = 12, fade = 1.2, at = Vector3.new(0, 1.5, 0) } },
	sounds = { { name = "heal", length = 2.2 } },
}
