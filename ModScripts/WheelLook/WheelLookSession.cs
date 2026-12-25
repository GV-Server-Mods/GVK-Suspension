using System;
using System.Collections.Generic;
using ProtoBuf;
using Sandbox.ModAPI;
using Sandbox.ModAPI.Interfaces.Terminal;
using VRage.Game;
using VRage.Game.Components;
using VRage.Game.ModAPI;
using VRage.ModAPI;
using VRage.Utils;

namespace GVK.WheelLook
{
    /// <summary>
    /// The "Wheel look" list on suspensions, and the messages that carry a pick to the server and from there to
    /// every player. The server decides and saves; players joining later get the pick with the suspension's storage.
    /// </summary>
    [MySessionComponentDescriptor(MyUpdateOrder.NoUpdate)]
    public class WheelLookSession : MySessionComponentBase
    {
        private const ushort CHANNEL = 47412;
        private const string CONTROL_ID = "GVK_WheelLook";

        [ProtoContract]
        public class LookMessage
        {
            [ProtoMember(1)]
            public long SuspensionId;

            [ProtoMember(2)]
            public byte Look;
        }

        public static WheelLookSession Instance { get; private set; }

        public WheelLookTable Table { get; private set; }
        public TankTracksLink Tracks { get; private set; }

        /// <summary>Suspensions with looks, on machines that show them (empty on a dedicated server).</summary>
        public readonly HashSet<WheelLookBlock> Blocks = new HashSet<WheelLookBlock>();

        public bool ShowsLooks { get; private set; }

        private IMyTerminalControlCombobox _control;

        public override void LoadData()
        {
            Instance = this;
            ShowsLooks = !MyAPIGateway.Utilities.IsDedicated;
            Table = new WheelLookTable(ModContext.ModPath);
            Tracks = new TankTracksLink(OnTrackCreated, OnTrackRemoved);
            MyAPIGateway.Multiplayer.RegisterSecureMessageHandler(CHANNEL, OnMessage);
        }

        /// <summary>
        /// Adds the list once a suspension exists. Any earlier and the game thinks the suspension's own controls are
        /// already made, and leaves them all out (MyTerminalControlFactory.AreControlsCreated).
        /// </summary>
        public void EnsureControl()
        {
            if (_control != null)
                return;

            _control = MyAPIGateway.TerminalControls.CreateControl<IMyTerminalControlCombobox, IMyMotorSuspension>(CONTROL_ID);
            _control.Title = MyStringId.GetOrCompute("Wheel look");
            _control.Tooltip = MyStringId.GetOrCompute("Changes how the wheel looks, not how it drives.\nA track hides your choice until it is removed.");
            _control.SupportsMultipleBlocks = true;
            _control.Visible = HasLooks;
            _control.ComboBoxContent = FillList;
            _control.Getter = GetLook;
            _control.Setter = PickLook;
            MyAPIGateway.TerminalControls.AddControl<IMyMotorSuspension>(_control);
        }

        protected override void UnloadData()
        {
            MyAPIGateway.Multiplayer.UnregisterSecureMessageHandler(CHANNEL, OnMessage);
            Tracks?.Close();
            Blocks.Clear();
            Instance = null;
        }

        private static WheelLookBlock LogicOf(IMyEntity block)
        {
            return block?.GameLogic?.GetAs<WheelLookBlock>();
        }

        private static bool HasLooks(IMyTerminalBlock block)
        {
            var logic = LogicOf(block);
            return logic != null && logic.HasLooks;
        }

        private static void FillList(List<MyTerminalControlComboBoxItem> items)
        {
            for (int look = 0; look < WheelLookTable.NAMES.Length; look++)
                items.Add(new MyTerminalControlComboBoxItem { Key = look, Value = MyStringId.GetOrCompute(WheelLookTable.NAMES[look]) });
        }

        private static long GetLook(IMyTerminalBlock block)
        {
            return LogicOf(block)?.Look ?? WheelLookTable.STOCK;
        }

        private static void PickLook(IMyTerminalBlock block, long value)
        {
            var logic = LogicOf(block);
            if (logic == null || !logic.HasLooks || value < 0 || value >= WheelLookTable.NAMES.Length)
                return;

            // Shown at once for the player who picked; a server that refuses sends the old look back
            logic.SetLook((byte)value);
            var data = Pack(block.EntityId, logic.Look);
            if (MyAPIGateway.Multiplayer.IsServer)
                MyAPIGateway.Multiplayer.SendMessageToOthers(CHANNEL, data);
            else
                MyAPIGateway.Multiplayer.SendMessageToServer(CHANNEL, data);
        }

        private static byte[] Pack(long suspensionId, byte look)
        {
            return MyAPIGateway.Utilities.SerializeToBinary(new LookMessage { SuspensionId = suspensionId, Look = look });
        }

        private void OnMessage(ushort channel, byte[] data, ulong sender, bool fromServer)
        {
            LookMessage message;
            try
            {
                message = MyAPIGateway.Utilities.SerializeFromBinary<LookMessage>(data);
            }
            catch (Exception e)
            {
                MyLog.Default.WriteLineAndConsole("[GVK_Suspension] Wheel look: unreadable message from " + sender + ": " + e.Message);
                return;
            }

            if (message == null || message.Look >= WheelLookTable.NAMES.Length)
                return;

            var suspension = MyAPIGateway.Entities.GetEntityById(message.SuspensionId) as IMyMotorSuspension;
            var logic = LogicOf(suspension);
            if (logic == null || !logic.HasLooks)
                return;

            if (!MyAPIGateway.Multiplayer.IsServer)
            {
                if (fromServer)
                    ShowPick(logic, message.Look);
                return;
            }

            if (!MyAPIGateway.Session.IsUserAdmin(sender) && !MayUse(suspension.CubeGrid, MyAPIGateway.Players.TryGetIdentityId(sender)))
            {
                MyAPIGateway.Multiplayer.SendMessageTo(CHANNEL, Pack(message.SuspensionId, logic.Look), sender);
                return;
            }

            ShowPick(logic, message.Look);
            MyAPIGateway.Multiplayer.SendMessageToOthers(CHANNEL, data);
        }

        // The game's rule for blocks that can't be owned (HasPlayerAccessToBlockWithoutOwnership); HasPlayerAccess passes everyone
        private static bool MayUse(IMyCubeGrid grid, long identityId)
        {
            if (grid.BigOwners.Count == 0 || grid.BigOwners.Contains(identityId))
                return true;

            var faction = MyAPIGateway.Session.Factions.TryGetPlayerFaction(identityId);
            if (faction == null)
                return false;

            foreach (long owner in grid.BigOwners)
            {
                if (faction.IsMember(owner))
                    return true;
            }
            return false;
        }

        private void ShowPick(WheelLookBlock logic, byte look)
        {
            logic.SetLook(look);
            if (ShowsLooks)
                _control?.UpdateVisual();
        }

        private void OnTrackCreated(long trackId)
        {
            foreach (var block in Blocks)
                block.Refresh();
        }

        // The track is already gone, so nothing says which suspensions it ran over
        private void OnTrackRemoved(long trackId)
        {
            foreach (var block in Blocks)
                block.Refresh(trackRemoved: true);
        }
    }
}
