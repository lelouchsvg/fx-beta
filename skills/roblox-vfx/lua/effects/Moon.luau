-- A painted purple-to-pink crescent with a cream edge and a trail of sparkles. Faces the camera.
local K = 8 / 735 -- studs per picture pixel
local function at(x: number, y: number): Vector3
	return Vector3.new((x - 367.5) * K, (354.5 - y) * K, 0)
end

local layers = {
	{ name = "draw", tex = "moon_in", book = 4, n = 1, life = 0.14, size = 4 },
	{ name = "hold", tex = "moon", n = 1, delay = 0.14, life = 0.3, size = { 0, 4, 1, 4.03 } },
	{ name = "tear", tex = "moon_out", book = 4, n = 1, delay = 0.44, life = 0.34, size = { 0, 4.03, 1, 4.1 } },
}

local rgb = Color3.fromRGB
local peach, gold, rose = rgb(252, 204, 162), rgb(250, 236, 160), rgb(240, 160, 145)
-- x, y, width (picture pixels), colour
for i, s in {
	{ 348, 121, 13, peach }, { 556, 176, 17, peach }, { 627, 277, 18, peach }, { 642, 329, 17, gold },
	{ 662, 397, 13, peach }, { 645, 423, 13, rose }, { 652, 466, 21, rose }, { 638, 511, 11, peach },
	{ 638, 535, 10, peach }, { 609, 563, 12, gold }, { 640, 575, 33, peach }, { 612, 598, 17, gold },
} do
	local size = s[3] / 0.6 * K / 2 -- a particle draws twice its Size across
	table.insert(layers, {
		name = "spark" .. i, tex = "spark", n = 1, at = at(s[1], s[2]), color = s[4],
		delay = 0.04 + i * 0.012, life = 0.6, z = 0.3,
		size = { 0, size, 0.14, size * 1.3, 0.3, size, 0.7, size * 0.9, 1, 0 },
	})
end
for _, layer in layers do
	layer.color = layer.color or Color3.new(1, 1, 1)
end

return {
	name = "Moon",
	billboard = true,
	layers = layers,
	lights = { { color = rgb(235, 160, 210), brightness = 3, range = 14, delay = 0.08, fade = 0.5 } },
	sounds = { { name = "moon", length = 1.3 } },
}
