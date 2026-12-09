-- Base3D native integration test. Installed only in disposable test worlds.
-- SPDX-License-Identifier: MIT

local phase = core.settings:get("base3d_smoke_phase")
local mode = core.settings:get("base3d_smoke_mode")
local token = core.settings:get("base3d_smoke_token")
local storage = core.get_mod_storage()
local checks = {}
local finished = false
local chest_pos = { x = 1, y = 33, z = 1 }
local stone_pos = { x = 2, y = 33, z = 1 }
local removed_pos = { x = 3, y = 33, z = 1 }

local function record(name)
	checks[#checks + 1] = name
end

local function finish(status, reason)
	if finished then return end
	finished = true
	local report = {
		status = status, mode = mode, phase = phase, token = token,
		checks = checks, reason = reason,
	}
	local encoded = assert(core.write_json(report))
	assert(core.safe_file_write(core.get_worldpath() .. "/base3d-smoke-" .. phase .. ".json", encoded))
	core.log(status == "pass" and "action" or "error", "[base3d_smoke] " .. encoded)
	core.request_shutdown("Base3D smoke test " .. status, false, 0)
end

local function guard(func)
	if finished then return end
	local ok, err = xpcall(func, debug.traceback)
	if not ok then finish("fail", tostring(err)) end
end

local function assert_craft(name, width, ingredients, expected)
	local result, decremented = core.get_craft_result({
		method = "normal", width = width, items = ingredients,
	})
	assert(result.item:to_string() == expected, name .. ": " .. result.item:to_string())
	for _, stack in ipairs(decremented.items) do
		assert(stack:is_empty(), name .. ": ingredients not consumed")
	end
	record(name)
end

local function check_loaded_game()
	assert(core.get_game_info().id == "voxelibre", "Wrong game loaded")
	assert(core.get_game_info().path == core.settings:get("base3d_smoke_game_path"), "A different VoxeLibre installation was loaded")
	assert(mode == "survival" or mode == "creative", "Unknown test mode")
	assert(mcl_gamemode.default_gamemode == mode, "Wrong default game mode")
	assert(core.settings:get_bool("enable_damage"), "Damage unexpectedly disabled")
	assert(mcl_hunger.get_active(), "Hunger system did not initialize")
	record("game_and_mode_loaded")
	for _, name in ipairs({
		"mcl_core:stone", "mcl_core:cobble", "mcl_core:tree", "mcl_core:wood",
		"mcl_core:water_source", "mcl_core:lava_source", "mcl_chests:chest_small",
		"mcl_crafting_table:crafting_table", "mcl_furnaces:furnace",
	}) do
		assert(core.registered_nodes[name], "Missing node: " .. name)
	end
	assert(core.registered_items["mcl_tools:pick_wood"], "Missing wooden pickaxe")
	assert(core.registered_entities["mobs_mc:zombie"], "Missing zombie")
	assert(core.registered_entities["mobs_mc:cow"], "Missing cow")
	for _, name in ipairs({"mcl_beds", "mcl_farming", "mcl_portals", "mcl_enchanting", "mesecons"}) do
		assert(core.get_modpath(name), "Missing gameplay mod: " .. name)
	end
	record("essential_content_registered")
end

local function check_recipes()
	assert_craft("log_to_four_planks", 1, {"mcl_core:tree"}, "mcl_core:wood 4")
	assert_craft("planks_to_four_sticks", 1, {"mcl_core:wood", "mcl_core:wood"}, "mcl_core:stick 4")
	assert_craft("crafting_table_2x2", 2, {
		"mcl_core:wood", "mcl_core:wood", "mcl_core:wood", "mcl_core:wood",
	}, "mcl_crafting_table:crafting_table")
	assert_craft("wooden_pickaxe_3x3", 3, {
		"mcl_core:wood", "mcl_core:wood", "mcl_core:wood",
		"", "mcl_core:stick", "", "", "mcl_core:stick", "",
	}, "mcl_tools:pick_wood")
	assert_craft("furnace_3x3", 3, {
		"mcl_core:cobble", "mcl_core:cobble", "mcl_core:cobble",
		"mcl_core:cobble", "", "mcl_core:cobble",
		"mcl_core:cobble", "mcl_core:cobble", "mcl_core:cobble",
	}, "mcl_furnaces:furnace")
	local cooked, remainder = core.get_craft_result({method = "cooking", width = 1, items = {"mcl_core:cobble"}})
	assert(cooked.item:get_name() == "mcl_core:stone" and cooked.time == 10, "Smelting recipe broken")
	assert(remainder.items[1]:is_empty(), "Cooking did not consume its input")
	local fuel, fuel_remainder = core.get_craft_result({method = "fuel", width = 1, items = {"mcl_core:coal_lump"}})
	assert(fuel.time == 80 and fuel_remainder.items[1]:is_empty(), "Coal fuel recipe broken")
	record("cooking_and_fuel")
end

local function write_world()
	assert(storage:get_string("saved_mode") == "", "Test world was not empty")
	assert(core.get_node(stone_pos).name ~= "ignore", "Generated area not available")
	core.set_node(chest_pos, {name = "mcl_chests:chest_small", param2 = 1})
	local meta = core.get_meta(chest_pos)
	meta:set_string("base3d_marker", "persistent-" .. mode)
	local inventory = meta:get_inventory()
	assert(inventory:get_size("main") == 27, "Chest did not initialize its inventory")
	inventory:set_stack("main", 1, "mcl_core:wood 4")
	local pick = ItemStack("mcl_tools:pick_wood")
	pick:set_wear(1234)
	pick:get_meta():set_string("base3d_marker", "kept-item-metadata")
	inventory:set_stack("main", 2, pick)
	core.set_node(stone_pos, {name = "mcl_core:stone"})
	core.set_node(removed_pos, {name = "mcl_core:wood"})
	core.remove_node(removed_pos)
	assert(core.get_node(removed_pos).name == "air", "Node removal failed")
	core.set_timeofday(0.5)
	storage:set_string("saved_mode", mode)
	record("nodes_chest_inventory_and_metadata_written")
	finish("pass")
end

local function reopen_world()
	assert(storage:get_string("saved_mode") == mode, "Mod storage did not survive restart")
	-- Load only. Generating here could conceal a missing world database.
	core.load_area(chest_pos, removed_pos)
	local chest = core.get_node(chest_pos)
	assert(chest.name == "mcl_chests:chest_small" and chest.param2 == 1, "Chest did not survive restart")
	assert(core.get_node(stone_pos).name == "mcl_core:stone", "Placed node did not survive restart")
	assert(core.get_node(removed_pos).name == "air", "Removed node reappeared")
	local meta = core.get_meta(chest_pos)
	assert(meta:get_string("base3d_marker") == "persistent-" .. mode, "Node metadata lost")
	local inventory = meta:get_inventory()
	assert(inventory:get_size("main") == 27, "Chest size lost")
	assert(inventory:get_stack("main", 1):to_string() == "mcl_core:wood 4", "Chest contents lost")
	local pick = inventory:get_stack("main", 2)
	assert(pick:get_name() == "mcl_tools:pick_wood" and pick:get_wear() == 1234, "Tool wear lost")
	assert(pick:get_meta():get_string("base3d_marker") == "kept-item-metadata", "Item metadata lost")
	assert(math.abs(core.get_timeofday() - 0.5) < 0.001, "World time did not survive restart")
	record("world_reloaded_without_generation")
	record("nodes_inventory_wear_metadata_and_time_persisted")
	finish("pass")
end

core.register_on_mods_loaded(function()
	core.after(0, function()
		guard(function()
			check_loaded_game()
			if phase == "reload" then
				reopen_world()
				return
			end
			assert(phase == "create", "Unknown test phase")
			check_recipes()
			local generated = 0
			core.emerge_area(chest_pos, removed_pos, function(_, action, remaining)
				guard(function()
					assert(action ~= core.EMERGE_ERRORED and action ~= core.EMERGE_CANCELLED, "Map generation failed")
					if action == core.EMERGE_GENERATED then generated = generated + 1 end
					if remaining == 0 then
						assert(generated > 0, "A new world did not generate terrain")
						record("v7_terrain_generated")
						core.after(0, function() guard(write_world) end)
					end
				end)
			end)
		end)
	end)
end)

core.after(120, function() finish("fail", "Lua smoke test timed out") end)
