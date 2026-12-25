-- A hand-drawn cartoon explosion, eight drawings. Faces the camera.
return {
	name = "Pop",
	billboard = true,
	layers = {
		{ name = "boom", tex = "pop", book = 4, n = 1, life = 0.56, size = 4, color = Color3.new(1, 1, 1) },
	},
	lights = { { color = Color3.fromRGB(255, 150, 40), brightness = 5, range = 18, fade = 0.35 } },
	shake = { amp = 0.45, time = 0.25 },
	sounds = { { name = "pop", length = 1.6 } },
}
