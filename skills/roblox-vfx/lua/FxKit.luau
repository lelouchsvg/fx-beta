--!strict
-- FxKit: build and play layered particle VFX from a plain table.
-- Put this ModuleScript and the effect modules in ReplicatedStorage and call play() on the CLIENT:
--     FxKit.play(require(effects.Moon), root.CFrame, { scale = 1.5 })
local RunService = game:GetService("RunService")
local TweenService = game:GetService("TweenService")
local Lighting = game:GetService("Lighting")

local FxKit = {}

-- Upload the PNGs in textures/ and put their ids here ("rbxassetid://123").
-- A name not listed here loads from FxKit.root, which works only in Studio on a PC where install_local.py was run.
FxKit.textures = {} :: { [string]: string }
FxKit.root = "rbxasset://textures/fxkit/"
-- Sounds by name, the same way: FxKit.sounds.moon = "rbxassetid://123" (or a list of takes). Unset is silent.
FxKit.sounds = {} :: { [string]: string | { string } }

local ORIENT = {
	camera = Enum.ParticleOrientation.FacingCamera,
	upright = Enum.ParticleOrientation.FacingCameraWorldUp,
	velocity = Enum.ParticleOrientation.VelocityParallel,
	flat = Enum.ParticleOrientation.VelocityPerpendicular,
}

export type Options = {
	scale: number?,
	sounds: { [string]: string | { string } }?, -- overrides FxKit.sounds for this call
	volume: number?,
	camera: boolean?, -- false disables shake, flash and FOV punch
}

local function sequence(t: any, k: number): NumberSequence
	if type(t) == "number" then
		return NumberSequence.new(t * k)
	end
	local keys = {}
	for i = 1, #t, 2 do
		table.insert(keys, NumberSequenceKeypoint.new(t[i], t[i + 1] * k))
	end
	return NumberSequence.new(keys)
end

local function range(v: any, k: number): NumberRange
	if type(v) == "table" then
		return NumberRange.new(v[1] * k, v[2] * k)
	end
	return NumberRange.new(v * k)
end

local function emitter(layer, k: number): ParticleEmitter
	local e = Instance.new("ParticleEmitter")
	e.Name = layer.name
	e.Enabled = false
	e.Rate = layer.rate or 0
	e.Texture = FxKit.textures[layer.tex] or (FxKit.root .. layer.tex .. ".png")
	e.Color = ColorSequence.new(layer.color or Color3.new(1, 1, 1))
	e.Size = sequence(layer.size, k)
	e.Transparency = sequence(layer.tr or { 0, 0, 1, 0 }, 1)
	e.Lifetime = range(layer.life, 1)
	e.Speed = range(layer.speed or 0.001, k)
	e.Drag = layer.drag or 0
	e.Acceleration = Vector3.new(0, (layer.accel or 0) * k, 0)
	local spread = layer.spread or 0
	e.SpreadAngle = if type(spread) == "table" then Vector2.new(spread[1], spread[2]) else Vector2.new(spread, spread)
	e.Rotation = range(layer.rot or 0, 1)
	e.RotSpeed = range(layer.spin or 0, 1)
	e.Orientation = ORIENT[layer.orient or "camera"]
	e.Brightness = layer.bright or 1
	e.LightEmission = layer.emission or 0
	e.LightInfluence = 0
	e.ZOffset = (layer.z or 0) * k
	e.LockedToPart = layer.locked or false
	if layer.dir then
		e.EmissionDirection = Enum.NormalId[layer.dir]
	end
	if layer.squash then
		e.Squash = sequence(layer.squash, 1)
	end
	if layer.book then -- a 4x4 flipbook played once over the particle's life
		e.FlipbookLayout = Enum.ParticleFlipbookLayout.Grid4x4
		e.FlipbookMode = Enum.ParticleFlipbookMode.OneShot
		e.FlipbookBlendFrames = false -- hard frame changes read as hand drawn
	end
	e:SetAttribute("EmitCount", layer.n or 0)
	e:SetAttribute("EmitDelay", layer.delay or 0)
	e:SetAttribute("EmitDuration", layer.duration)
	return e
end

-- One invisible anchored part holding every attachment, emitter and light of an effect.
function FxKit.build(spec, opts: Options?): Part
	local k = (opts and opts.scale) or 1
	local root = Instance.new("Part")
	root.Name = "Fx_" .. spec.name
	root.Anchored, root.CanCollide, root.CanQuery, root.CanTouch = true, false, false, false
	root.Transparency = 1
	root.Size = Vector3.one * 0.2

	local attachments: { [string]: Attachment } = {}
	-- aim turns the attachment so that "Top" (the default emission direction) points that way
	local function attach(at: Vector3?, tilt: Vector3?, aim: Vector3?): Attachment
		local p, r = at or Vector3.zero, tilt or Vector3.zero
		local key = tostring(p) .. tostring(r) .. tostring(aim)
		if not attachments[key] then
			local a = Instance.new("Attachment")
			local turn = CFrame.fromEulerAnglesYXZ(math.rad(r.X), math.rad(r.Y), math.rad(r.Z))
			if aim then
				local up = aim.Unit
				local axis = Vector3.yAxis:Cross(up)
				turn = if axis.Magnitude > 1e-4
					then CFrame.fromAxisAngle(axis.Unit, math.acos(math.clamp(up.Y, -1, 1)))
					else CFrame.Angles(if up.Y < 0 then math.pi else 0, 0, 0)
			end
			a.CFrame = CFrame.new(p * k) * turn
			a.Parent = root
			attachments[key] = a
		end
		return attachments[key]
	end

	for _, layer in spec.layers do
		emitter(layer, k).Parent = attach(layer.at, layer.tilt, layer.aim)
	end
	for _, l in spec.lights or {} do
		local light = Instance.new("PointLight")
		light.Color = l.color
		light.Brightness = l.brightness
		light.Range = l.range * k
		light.Shadows = false
		light.Enabled = false
		light:SetAttribute("Delay", l.delay or 0)
		light:SetAttribute("Fade", l.fade or 0.3)
		light.Parent = attach(l.at, nil)
	end
	return root
end

local function playSound(root: BasePart, id: string, volume: number)
	local camera = workspace.CurrentCamera
	-- games that set SoundService.ListenerLocation already have a listener here
	if camera and not camera:FindFirstChildOfClass("AudioListener") then
		local listener = Instance.new("AudioListener")
		listener.Parent = camera
		local output = Instance.new("AudioDeviceOutput")
		output.Parent = camera
		local wire = Instance.new("Wire")
		wire.SourceInstance, wire.TargetInstance = listener, output
		wire.Parent = listener
	end
	local player = Instance.new("AudioPlayer")
	player.Asset = id
	player.Volume = volume
	player.PlaybackSpeed = 0.95 + math.random() * 0.1 -- repeats never sound identical
	local emit = Instance.new("AudioEmitter")
	local wire = Instance.new("Wire")
	wire.SourceInstance, wire.TargetInstance = player, emit
	player.Parent, emit.Parent, wire.Parent = root, root, root
	player:Play()
end

local function shake(cfg, origin: Vector3)
	local camera = workspace.CurrentCamera
	local start = os.clock()
	local name = "FxShake" .. tostring(start)
	local far = math.clamp(1 - ((camera.CFrame.Position - origin).Magnitude - 20) / 60, 0, 1)
	RunService:BindToRenderStep(name, Enum.RenderPriority.Camera.Value + 1, function()
		local t = (os.clock() - start) / cfg.time
		if t >= 1 then
			RunService:UnbindFromRenderStep(name)
			return
		end
		local a = cfg.amp * far * (1 - t) ^ 2
		camera.CFrame *= CFrame.new((math.noise(t * 31, 0.5) * 2) * a, (math.noise(0.5, t * 37) * 2) * a, 0)
	end)
end

local function screenFlash(cfg)
	local cc = Instance.new("ColorCorrectionEffect")
	cc.TintColor = Color3.new(1, 1, 1):Lerp(cfg.color, cfg.amount or 0.35)
	cc.Brightness = cfg.brightness or 0.12
	cc.Parent = Lighting
	TweenService:Create(cc, TweenInfo.new(cfg.time or 0.2), { TintColor = Color3.new(1, 1, 1), Brightness = 0 }):Play()
	task.delay((cfg.time or 0.2) + 0.05, cc.Destroy, cc)
end

local function fovKick(cfg)
	local camera = workspace.CurrentCamera
	local base = camera.FieldOfView
	camera.FieldOfView = base + cfg.kick
	TweenService:Create(camera, TweenInfo.new(cfg.time or 0.25, Enum.EasingStyle.Quad), { FieldOfView = base }):Play()
end

local function longest(spec): number
	local t = 0
	for _, layer in spec.layers do
		local life = if type(layer.life) == "table" then layer.life[2] else layer.life
		t = math.max(t, (layer.delay or 0) + (layer.duration or 0) + life)
	end
	return t
end

-- A billboard effect is a flat composition: its offsets are right/up as the camera sees them.
-- An upright one stands on the floor and only turns to face the camera.
local function place(spec, at: CFrame): CFrame
	if spec.billboard then
		return CFrame.new(at.Position) * workspace.CurrentCamera.CFrame.Rotation
	elseif spec.upright then
		local _, yaw = workspace.CurrentCamera.CFrame:ToOrientation()
		return CFrame.new(at.Position) * CFrame.Angles(0, yaw, 0)
	end
	return at
end

-- Fire and forget. Returns the part so a projectile or aura can move it.
function FxKit.play(spec, at: CFrame, opts: Options?): Part
	local o: Options = opts or {}
	local root = FxKit.build(spec, o)
	root.CFrame = place(spec, at)
	root.Parent = workspace
	for _, d in root:GetDescendants() do
		if d:IsA("ParticleEmitter") then
			local delay = d:GetAttribute("EmitDelay") :: number
			local hold = d:GetAttribute("EmitDuration") :: number?
			task.delay(delay, function()
				if hold then
					d.Enabled = true
					task.delay(hold, function()
						d.Enabled = false
					end)
				else
					d:Emit(d:GetAttribute("EmitCount") :: number)
				end
			end)
		elseif d:IsA("PointLight") then
			task.delay(d:GetAttribute("Delay") :: number, function()
				d.Enabled = true
				TweenService:Create(d, TweenInfo.new(d:GetAttribute("Fade") :: number), { Brightness = 0 }):Play()
			end)
		end
	end

	local longestSound = 0
	for _, cue in spec.sounds or {} do
		local id = (o.sounds and o.sounds[cue.name]) or FxKit.sounds[cue.name]
		if type(id) == "table" then
			id = id[math.random(#id)]
		end
		if id then
			longestSound = math.max(longestSound, (cue.delay or 0) + (cue.length or 4))
			task.delay(cue.delay or 0, playSound, root, id, (cue.volume or 1) * (o.volume or 1))
		end
	end
	if RunService:IsClient() and o.camera ~= false then
		if spec.shake then
			task.delay(spec.shake.delay or 0, shake, spec.shake, at.Position)
		end
		if spec.flash then
			task.delay(spec.flash.delay or 0, screenFlash, spec.flash)
		end
		if spec.fov then
			task.delay(spec.fov.delay or 0, fovKick, spec.fov)
		end
	end
	task.delay(math.max(longest(spec), longestSound) + 0.5, root.Destroy, root)
	return root
end

-- Studio preview: hold the effect exactly t seconds after it starts, for screenshots in Edit mode.
-- Point the Studio camera at the effect first: particles that are off screen do not simulate.
function FxKit.freeze(spec, at: CFrame, t: number, opts: Options?): Part
	local old = workspace:FindFirstChild("FxFreeze")
	if old then
		old:Destroy()
	end
	local root = FxKit.build(spec, opts)
	root.Name, root.CFrame, root.Parent = "FxFreeze", place(spec, at), workspace
	local list = {}
	for _, d in root:GetDescendants() do
		if d:IsA("ParticleEmitter") then
			table.insert(list, d)
		end
	end
	-- the first emit of a texture draws nothing until it has downloaded
	for _, e in list do
		e:Emit(1)
	end
	task.wait(0.4)
	for _, e in list do
		e:Clear()
	end
	for _, e in list do
		local delay = e:GetAttribute("EmitDelay") :: number
		local hold = e:GetAttribute("EmitDuration") :: number?
		if hold then
			-- continuous layers are emitted one by one: toggling Enabled is unreliable in Edit mode
			for i = 0, math.floor(math.min(hold, t - delay) * e.Rate) - 1 do
				task.delay(delay + i / e.Rate, e.Emit, e, 1)
			end
		elseif delay < t then
			task.delay(delay, e.Emit, e, e:GetAttribute("EmitCount") :: number)
		end
	end
	task.wait(t)
	for _, e in list do
		e.TimeScale = 0
	end
	for _, d in root:GetDescendants() do
		if d:IsA("PointLight") then
			local age = t - (d:GetAttribute("Delay") :: number)
			d.Enabled = age >= 0
			d.Brightness *= math.clamp(1 - age / (d:GetAttribute("Fade") :: number), 0, 1)
		end
	end
	return root
end

-- particle budget: the most particles one play() can have alive at once
function FxKit.count(spec): number
	local n = 0
	for _, layer in spec.layers do
		n += layer.n or math.ceil((layer.rate or 0) * math.min(layer.duration or 0, if type(layer.life) == "table" then layer.life[2] else layer.life))
	end
	return n
end

return FxKit
