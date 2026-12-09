-- Installed only in a disposable world by scripts/smoke_client.py.
-- SPDX-License-Identifier: MIT

local token = core.settings:get("base3d_client_smoke_token")
local expected_player = core.settings:get("base3d_client_smoke_player")
local finished = false
local measurements = {}

local function finish(status, reason)
	if finished then return end
	finished = true
	local report = {
		status = status, token = token, player = expected_player,
		measurements = measurements, reason = reason,
		input_tested = false, fps_benchmarked = false,
	}
	local encoded = assert(core.write_json(report))
	assert(core.safe_file_write(core.get_worldpath() .. "/base3d-client-smoke.json", encoded))
	core.log(status == "pass" and "action" or "error", "[base3d_client_smoke] " .. encoded)
	core.request_shutdown("Base3D graphical client smoke " .. status, false, 0)
end

core.register_on_joinplayer(function(player)
	local name = player:get_player_name()
	-- Allow ordinary game join callbacks and the graphical client to run.
	core.after(2, function()
		if finished then return end
		local ok, reason = xpcall(function()
			assert(token and token ~= "", "Missing test token")
			assert(name == expected_player, "Unexpected player joined")
			local connected = core.get_player_by_name(name)
			assert(connected and connected:is_player(), "Player disconnected")
			assert(core.get_player_information(name), "No client connection information")
			assert(core.get_game_info().id == "voxelibre", "Wrong game loaded")
			assert(core.get_game_info().path == core.settings:get("base3d_client_smoke_game_path"),
				"A different game installation was loaded")
			assert(not core.is_creative_enabled(name), "Expected survival mode")
			local inv = connected:get_inventory()
			measurements = {
				main_slots = inv:get_size("main"), craft_slots = inv:get_size("craft"),
				craft_width = inv:get_width("craft"), hotbar_slots = connected:hud_get_hotbar_itemcount(),
				hp = connected:get_hp(),
			}
			assert(measurements.main_slots == 36, "Expected 36 inventory slots")
			assert(measurements.craft_slots == 4 and measurements.craft_width == 2,
				"Expected the 2x2 player crafting grid")
			assert(measurements.hotbar_slots == 9, "Expected 9 hotbar slots")
			assert(measurements.hp > 0, "Player is not alive")
		end, debug.traceback)
		finish(ok and "pass" or "fail", not ok and tostring(reason) or nil)
	end)
end)

core.after(120, function()
	finish("fail", "No player completed the graphical-client join checks")
end)
