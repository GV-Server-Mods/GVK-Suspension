using System;
using Sandbox.Common.ObjectBuilders;
using Sandbox.Definitions;
using Sandbox.Game.Entities;
using Sandbox.Game.EntityComponents;
using Sandbox.ModAPI;
using VRage.Game.Components;
using VRage.Game.Entity;
using VRage.Game.ModAPI;
using VRage.ModAPI;
using VRage.ObjectBuilders;
using VRageMath;

namespace GVK.WheelLook
{
    /// <summary>
    /// A suspension's chosen wheel look, saved in its mod storage, and the wheel that shows it. Only the picture
    /// changes, on each player's own game: the wheel keeps its collision, so every look drives the same.
    /// Runs on events only, never on an update.
    /// </summary>
    [MyEntityComponentDescriptor(typeof(MyObjectBuilder_MotorSuspension), false)]
    public class WheelLookBlock : MyGameLogicComponent
    {
        // Declared in Data/EntityComponents_WheelLook.sbc, without which the game doesn't save it
        private static readonly Guid STORAGE_KEY = new Guid("1BF12DA5-C732-4FD8-907C-85446D067C0B");

        private IMyMotorSuspension _suspension;
        private MyCubeBlock _wheel;
        private string[] _wheelModels;
        private bool _changingModel;

        public byte Look { get; private set; }

        /// <summary>Whether the wheel this suspension builds has looks to pick from.</summary>
        public bool HasLooks { get; private set; }

        public override void Init(MyObjectBuilder_EntityBase objectBuilder)
        {
            _suspension = (IMyMotorSuspension)Entity;
            NeedsUpdate |= MyEntityUpdateEnum.BEFORE_NEXT_FRAME;
        }

        public override void UpdateOnceBeforeFrame()
        {
            var session = WheelLookSession.Instance;
            if (session == null || _suspension.MarkedForClose)
                return;

            session.EnsureControl();
            HasLooks = WheelHasLooks(session);
            if (!HasLooks)
                return;

            Look = ReadStorage();
            if (!session.ShowsLooks)
                return;

            session.Blocks.Add(this);
            _suspension.OnAttachedChanged += OnAttachedChanged;
            HookWheel();
        }

        public override void Close()
        {
            if (_suspension != null)
                _suspension.OnAttachedChanged -= OnAttachedChanged;
            UnhookWheel();
            WheelLookSession.Instance?.Blocks.Remove(this);
        }

        public void SetLook(byte look)
        {
            if (!HasLooks || look == Look)
                return;

            Look = look;
            WriteStorage();
            Refresh();
        }

        /// <summary>
        /// Shows the picked look, or the stock wheel on a track. Another mod's model stays, or both mods would swap it
        /// back and forth until the game crashes; trackRemoved replaces it, since a broken track leaves its own behind.
        /// </summary>
        public void Refresh(bool trackRemoved = false)
        {
            var session = WheelLookSession.Instance;
            if (session == null || _changingModel || _wheel == null || _wheelModels == null || _wheel.MarkedForClose)
                return;

            Matrix unused;
            string stock = ((IMySlimBlock)_wheel.SlimBlock).CalculateCurrentModel(out unused);
            if (!WheelLookTable.SameModel(stock, _wheel.BlockDefinition.Model))
                return; // A build stage: the game shows that

            bool onTrack = session.Tracks.IsOnTrack(_suspension.EntityId);
            string wanted = onTrack || Look == WheelLookTable.STOCK ? stock : _wheelModels[Look];
            string shown = ((IMyEntity)_wheel).Model.AssetName;
            if (WheelLookTable.SameModel(shown, wanted))
                return;

            bool ours = WheelLookTable.SameModel(shown, stock) || WheelLookTable.IsLookModel(_wheelModels, shown);
            if (ours || (trackRemoved && !onTrack))
                ChangeModel(wanted);
        }

        // Refreshing the model raises OnModelRefresh, which must not start another refresh
        private void ChangeModel(string model)
        {
            _changingModel = true;
            try
            {
                string collision = ((IMyModel)_wheel.ModelCollision).AssetName;
                _wheel.RefreshModels(model, collision);
                _wheel.Render.RemoveRenderObjects();
                _wheel.Render.AddRenderObjects();
            }
            finally
            {
                _changingModel = false;
            }
        }

        private void OnAttachedChanged(IMyMechanicalConnectionBlock suspension)
        {
            HookWheel();
        }

        private void HookWheel()
        {
            var wheel = _suspension.Top as MyCubeBlock;
            if (wheel == _wheel)
                return;

            UnhookWheel();
            if (wheel == null || WheelLookSession.Instance == null)
                return;

            _wheel = wheel;
            _wheelModels = WheelLookSession.Instance.Table.ModelsFor(wheel.BlockDefinition.Id.SubtypeName);
            // Painting, welding and grid changes put the stock model back and raise this
            _wheel.OnModelRefresh += OnWheelModelRefresh;
            Refresh();
        }

        private void UnhookWheel()
        {
            if (_wheel != null)
                _wheel.OnModelRefresh -= OnWheelModelRefresh;
            _wheel = null;
            _wheelModels = null;
        }

        private void OnWheelModelRefresh(MyEntity wheel)
        {
            Refresh();
        }

        private bool WheelHasLooks(WheelLookSession session)
        {
            var definition = _suspension.SlimBlock.BlockDefinition as MyMechanicalConnectionBlockBaseDefinition;
            if (definition == null || string.IsNullOrEmpty(definition.TopPart))
                return false;

            var wheels = MyDefinitionManager.Static.TryGetDefinitionGroup(definition.TopPart);
            var wheel = wheels == null ? null : wheels[definition.CubeSize];
            return wheel != null && session.Table.ModelsFor(wheel.Id.SubtypeName) != null;
        }

        private byte ReadStorage()
        {
            string text;
            byte look;
            if (_suspension.Storage == null || !_suspension.Storage.TryGetValue(STORAGE_KEY, out text)
                || !byte.TryParse(text, out look) || look >= WheelLookTable.NAMES.Length)
                return WheelLookTable.STOCK;
            return look;
        }

        // On every machine, so a blueprint a player copies from their own game keeps the look
        private void WriteStorage()
        {
            if (Look == WheelLookTable.STOCK)
            {
                _suspension.Storage?.RemoveValue(STORAGE_KEY);
                return;
            }

            if (_suspension.Storage == null)
                _suspension.Storage = new MyModStorageComponent();
            _suspension.Storage.SetValue(STORAGE_KEY, Look.ToString());
        }
    }
}
