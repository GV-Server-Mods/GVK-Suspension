using System;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using Digi.TankTracks.API;
using Digi.TankTracks.API.Client;
using Sandbox.Definitions;
using Sandbox.Game.Entities;
using Sandbox.ModAPI;
using Sandbox.ModAPI.Interfaces.Terminal;
using VRage.Game;
using VRage.Game.Components;
using VRage.Game.ModAPI;
using VRage.ModAPI;
using VRageMath;

namespace SETestKit
{
	/// <summary>
	/// GVK_Suspension's own setk do commands (hub #846): build a track on a test rover through the Tank Tracks API,
	/// the same calls the Tank Tracks builder tool makes, so a scenario can swap designs and take pictures. A command
	/// that finds a problem throws, and its message is what setk prints. Compiled into the mod only while it is tested.
	/// The TankTracksApi_*.cs files beside this one are Digi's client API, copied unchanged from the Tank Tracks
	/// Framework (Workshop 3208995513).
	/// </summary>
	[MySessionComponentDescriptor(MyUpdateOrder.NoUpdate)]
	public class SuspensionCommands : MySessionComponentBase
	{
		const long Channel = 5369732112; // SETestKit's bridge, as in the kit's ModCommands.cs

		// one suspension's wheel for tt-align (the game's mod whitelist prohibits Tuple)
		class WheelRow
		{
			public IMyMotorSuspension Block;
			public double Width;
			public double Radius;
		}

		TankTracksAPI api;

		void On(string verb, string usage, string explanation, Func<List<string>, string> run)
		{
			MyAPIGateway.Utilities.SendModMessage(Channel, new object[] { verb, usage, run });
		}

		void Adds<T>(string name, string explanation, Func<T, object> read) where T : class
		{
			Func<object, object> reads = item =>
			{
				var slim = item as IMySlimBlock;
				T found = item as T ?? (slim == null ? null : slim.FatBlock as T);
				return found == null ? null : read(found);
			};
			Func<object, string, bool> writes = (item, text) => false;
			MyAPIGateway.Utilities.SendModMessage(Channel, new object[] { name, reads, writes });
		}

		// Every mod has loaded by now, the bridge included.
		public override void BeforeStart() { Register(); }

		public override void LoadData()
		{
			api = new TankTracksAPI();
		}

		protected override void UnloadData()
		{
			if (api != null)
				api.UnloadData();
		}

		void Register()
		{
			On("tt-status", "tt-status", "whether the Tank Tracks framework answered, and its designs", words =>
			{
				Ready();
				return api.Definitions.Designs.Count + " designs, " + api.Definitions.Tracks.Count + " tracks, "
					+ api.Definitions.Blocks.Count + " roller blocks: " + string.Join(", ", api.Definitions.Designs.Keys.OrderBy(x => x));
			});

			On("tt-designs", "tt-designs <grid> [left|right]", "the designs the builder's picker offers for a side of a grid, in its order", words =>
			{
				Ready();
				var builder = api.NewTrackBuilder();
				try
				{
					var text = Fill(builder, Grid(words[0]), words.Count > 1 ? words[1] : "left");
					return text + "designs: " + string.Join(", ", builder.GetSupportedDesigns().ToList());
				}
				finally
				{
					builder.Cancel();
				}
			});

			On("track", "track <grid> <design> [left|right|both]", "builds a track of a design over the grid's rollers on one side or both (default both)", words =>
			{
				Ready();
				var grid = Grid(words[0]);
				var design = words[1];
				string sides = words.Count > 2 ? words[2] : "both";
				var text = new StringBuilder();
				foreach (var side in new[] { "left", "right" })
				{
					if (sides != "both" && sides != side)
						continue;
					var builder = api.NewTrackBuilder();
					text.Append(Fill(builder, grid, side));
					var designs = builder.GetSupportedDesigns().ToList();
					if (!designs.Contains(design))
					{
						builder.Cancel();
						throw new Exception(side + ": design " + design + " is not offered, only " + string.Join(", ", designs));
					}
					long id;
					string message;
					if (!builder.Finish(design, out id, out message, false))
						throw new Exception(side + ": " + message);
					text.Append(side + " track " + id + (message == null ? "" : " " + message) + "\n");
				}
				return text.ToString();
			});

			On("tt-align", "tt-align <grid> [left|right]", "the builder's alignment check (Tank Tracks Track.CheckAlignment) for one side, roller by roller: width, lateral center and the margin to the widest wheel's padded span", words =>
			{
				Ready();
				var grid = Grid(words[0]);
				string side = words.Count > 1 ? words[1] : "left";
				var rollers = Rollers(grid);
				double middle = rollers.Average(b => b.Position.X);
				var picked = rollers.Where(b => side == "left" ? b.Position.X < middle : b.Position.X > middle).OfType<IMyMotorSuspension>().ToList();
				var rows = new List<WheelRow>();
				var centers = new Dictionary<IMyMotorSuspension, Vector3D>();
				foreach (var s in picked)
				{
					if (s.Top == null)
						continue;
					WheelOverride wo;
					api.Definitions.WheelOverrides.TryGetValue(s.Top.BlockDefinition, out wo);
					double width = wo != null && wo.WidthOverride != null ? wo.WidthOverride.Value : s.Top.LocalAABB.Height;
					double radius = wo != null && wo.RadiusOverride != null ? wo.RadiusOverride.Value : s.Top.LocalAABB.Width / 2;
					double outOffset = wo != null && wo.OutOffset != null ? wo.OutOffset.Value : 0;
					// the builder's WorldCenter: the wheel's position pushed OutOffset along its suspension's up
					rows.Add(new WheelRow { Block = s, Width = width, Radius = radius });
					centers[s] = s.Top.PositionComp.GetPosition() + s.PositionComp.WorldMatrixRef.Up * outOffset;
				}
				if (rows.Count == 0)
					throw new Exception(side + ": no suspension with a wheel");
				var primary = rows.OrderByDescending(r => r.Width + r.Radius).First();
				// the check's Z axis is the primary suspension's up
				var axis = primary.Block.PositionComp.WorldMatrixRef.Up;
				double padded = primary.Width / 2 * 1.4;
				var text = new StringBuilder();
				text.Append(side + ": primary " + primary.Block.DefinitionDisplayNameText + " width " + primary.Width.ToString("0.###") + ", span +-" + padded.ToString("0.###") + "\n");
				foreach (var r in rows)
				{
					double d = axis.Dot(centers[r.Block] - centers[primary.Block]);
					double room = padded - (Math.Abs(d) + r.Width / 2);
					text.Append("  " + r.Block.DefinitionDisplayNameText + " width " + r.Width.ToString("0.###") + " radius " + r.Radius.ToString("0.###")
						+ " up.dot " + axis.Dot(r.Block.PositionComp.WorldMatrixRef.Up).ToString("0.##") + " off " + d.ToString("0.###") + " room " + room.ToString("0.###") + (room < 0 ? " TOO WIDE" : "") + "\n");
				}
				return text.ToString();
			});

			On("tt-wheels", "tt-wheels <grid>", "each suspension's cell and its wheel's position in the grid's own coordinates, in cells (x across the grid), as the wheel settles", words =>
			{
				Ready();
				var grid = Grid(words[0]);
				var inverse = MatrixD.Invert(grid.WorldMatrix);
				float size = grid.GridSize;
				var text = new StringBuilder();
				foreach (var s in Rollers(grid).OfType<IMyMotorSuspension>().OrderBy(b => b.Position.Z).ThenBy(b => b.Position.X))
				{
					if (s.Top == null)
						continue;
					var wheel = Vector3D.Transform(s.Top.PositionComp.GetPosition(), inverse) / size;
					var block = Vector3D.Transform(s.PositionComp.GetPosition(), inverse) / size;
					var up = Vector3D.TransformNormal(s.PositionComp.WorldMatrixRef.Up, inverse);
					text.Append(s.BlockDefinition.SubtypeName + " cell " + s.Position + " block center " + block.ToString("0.00") + " wheel " + wheel.ToString("0.00")
						+ " across " + (wheel.X - block.X).ToString("0.00") + " cells (" + ((wheel.X - block.X) * size).ToString("0.00") + " m), up " + up.ToString("0") + "\n");
				}
				return text.ToString();
			});

			On("untrack", "untrack <grid>", "deletes every track on the grid", words =>
			{
				Ready();
				var ids = new HashSet<long>();
				foreach (var block in Rollers(Grid(words[0])))
				{
					long id = api.GetTrackIdFromBlockId(block.EntityId);
					if (id != 0)
						ids.Add(id);
				}
				foreach (long id in ids)
					api.DeleteTrack(id, false);
				return ids.Count + " tracks deleted";
			});

			On("wheel-build", "wheel-build <grid> <left|right> <index> <percent>", "grinds or welds one wheel (index 0 is the front one) to a build percent, for the construction look", words =>
			{
				Ready();
				var grid = Grid(words[0]);
				var suspensions = Rollers(grid).OfType<IMyMotorSuspension>()
					.Where(s => words[1] == "left" ? s.Position.X < 0 : s.Position.X > 0)
					.OrderBy(s => s.Position.Z).ToList();
				int index = int.Parse(words[2]);
				if (index >= suspensions.Count || suspensions[index].Top == null)
					throw new Exception("no wheel " + index + " on the " + words[1] + " side");
				var slim = suspensions[index].Top.SlimBlock;
				float wanted = float.Parse(words[3]) / 100f;
				for (int i = 0; i < 40 && slim.BuildLevelRatio > wanted + 0.005f; i++)
					slim.DecreaseMountLevel(Math.Max(1f, slim.MaxIntegrity * 0.05f), null);
				for (int i = 0; i < 40 && slim.BuildLevelRatio < wanted - 0.005f; i++)
					slim.IncreaseMountLevel(Math.Max(1f, slim.MaxIntegrity * 0.05f), 0L);
				if (wanted >= 0.99f)
					slim.IncreaseMountLevel(slim.MaxIntegrity * 2f, 0L);
				return "wheel " + index + " at " + (int)(slim.BuildLevelRatio * 100) + "% built";
			});

			Adds<IMyCubeBlock>("trackid","the id of the track a roller block is part of, 0 for none", block =>
			{
				Ready();
				return api.GetTrackIdFromBlockId(block.EntityId);
			});

			Adds<IMyCubeBlock>("collisionmodel", "the model file a block's collision comes from, which a wheel look must not change", block =>
				((IMyModel)((MyCubeBlock)block).ModelCollision).AssetName);

			Adds<IMyMotorSuspension>("looklist", "whether the terminal shows the Wheel look list for a suspension", block =>
			{
				List<IMyTerminalControl> controls;
				MyAPIGateway.TerminalControls.GetControls<IMyMotorSuspension>(out controls);
				return controls.Count(c => c.Id == "GVK_WheelLook" && c.Visible(block)) == 1;
			});

			On("wheel-slashes", "wheel-slashes <forward|back>", "writes every wheel definition's model path with one kind of slash, as Pulsar's native Linux build does with / while a placed wheel's model reads with \\", words =>
			{
				bool forward = words[0] == "forward";
				int count = 0;
				foreach (var definition in MyDefinitionManager.Static.GetAllDefinitions().OfType<MyCubeBlockDefinition>())
				{
					if (definition.Model == null || !definition.Id.SubtypeName.Contains("RealWheel"))
						continue;
					definition.Model = forward ? definition.Model.Replace('\\', '/') : definition.Model.Replace('/', '\\');
					count++;
				}
				return count + " wheel definitions changed";
			});

			On("group-check", "group-check <subtype> <icon0> <icon1> <csvBlocks>", "checks a BlockVariantGroup's icons and member order in the engine", words =>
			{
				MyBlockVariantGroup group;
				if (!MyDefinitionManager.Static.GetBlockVariantGroupDefinitions().TryGetValue(words[0], out group) || group == null)
					throw new Exception("no BlockVariantGroup " + words[0]);
				if (group.Icons == null || group.Icons.Length != 2)
					throw new Exception(words[0] + " expected 2 icons, got " + (group.Icons == null ? 0 : group.Icons.Length));
				if (group.Icons[0].IndexOf(words[1], StringComparison.OrdinalIgnoreCase) < 0)
					throw new Exception(words[0] + " icon[0] was " + group.Icons[0]);
				if (group.Icons[1].IndexOf(words[2], StringComparison.OrdinalIgnoreCase) < 0)
					throw new Exception(words[0] + " icon[1] was " + group.Icons[1]);
				string actual = string.Join(",", group.Blocks.Select(b => b.Id.SubtypeName));
				if (actual != words[3])
					throw new Exception(words[0] + " blocks mismatch: got " + actual);
				return words[0] + ": 2 icons ok, " + group.Blocks.Length + " blocks in order";
			});
		}

		void Ready()
		{
			if (api == null || !api.Initialized)
				throw new Exception("the Tank Tracks framework has not answered (Workshop 3208995513 is not loaded)");
			if (api.Definitions == null)
				api.UpdateDefinitions();
		}

		static IMyCubeGrid Grid(string name)
		{
			var found = new HashSet<IMyEntity>();
			MyAPIGateway.Entities.GetEntities(found, e => e is IMyCubeGrid);
			var grid = found.Cast<IMyCubeGrid>().FirstOrDefault(g => g.DisplayName == name)
				?? found.Cast<IMyCubeGrid>().FirstOrDefault(g => g.DisplayName.IndexOf(name, StringComparison.OrdinalIgnoreCase) >= 0);
			if (grid == null)
				throw new Exception("no grid called " + name);
			return grid;
		}

		/// <summary>Suspensions and static rollers (Wheel 1x1, Track Wheel blocks) on the grid that Tank Tracks knows.</summary>
		List<IMyCubeBlock> Rollers(IMyCubeGrid grid)
		{
			var blocks = new List<IMySlimBlock>();
			grid.GetBlocks(blocks);
			return blocks.Select(b => b.FatBlock).Where(b => b != null && api.Definitions.Blocks.ContainsKey(b.BlockDefinition)).ToList();
		}

		/// <summary>Adds one side's rollers to the builder, the left side being the one at lower x of the grid.</summary>
		string Fill(TrackBuilderWrapper builder, IMyCubeGrid grid, string side)
		{
			var rollers = Rollers(grid);
			if (rollers.Count == 0)
				throw new Exception("no roller blocks on " + grid.DisplayName);
			double middle = rollers.Average(b => b.Position.X);
			var text = new StringBuilder();
			int added = 0;
			// front to back, so the builder meets them in the order the owner would click them
			foreach (var block in rollers.Where(b => side == "left" ? b.Position.X < middle : b.Position.X > middle).OrderBy(b => b.Position.Z))
			{
				string message;
				var state = builder.AddBlock(block, out message);
				if (state == State.Ok)
					added++;
				else
					text.Append(side + ": " + block.DefinitionDisplayNameText + " at " + block.Position + " " + state + ": " + message + "\n");
			}
			if (added == 0)
				throw new Exception(side + ": no roller was accepted\n" + text);
			text.Append(side + ": " + added + " rollers added\n");
			return text.ToString();
		}
	}
}
