-- Placing flat pictures and sprites of a floor effect exactly where a camera looking down `pitch` degrees saw them.
local Ground = {}

-- view: { pitch, box = {x0, y0, side}, mid = Vector3 (floor centre), studs }
function Ground.map(view)
	local t = math.tan(math.rad(10))
	local d = view.studs / 2 / t
	local p = math.rad(view.pitch)
	local eye = Vector3.new(0, d * math.sin(p), d * math.cos(p))
	local forward, up = -eye / d, Vector3.new(0, math.cos(p), -math.sin(p))
	local half = view.box[3] / 2
	local depth = (view.mid - eye):Dot(forward)
	local self = { perPixel = depth * t / half } -- studs per picture pixel at the floor centre
	function self.at(x: number, y: number): Vector3
		local right = (x - view.box[1] - half) / half * t
		local rise = (view.box[2] + half - y) / half * t
		return eye + (forward + Vector3.xAxis * right + up * rise) * depth - view.mid
	end
	self.up = up
	return self
end

return Ground
