using System;
using System.Collections.Generic;
using Sandbox.ModAPI;
using VRage.Game.ModAPI;
using IBuilderMethods = System.Collections.Generic.IReadOnlyDictionary<int, System.Delegate>;
using IGlobalMethods = System.Collections.Generic.IReadOnlyDictionary<int, System.Delegate>;
using ITrackMethods = System.Collections.Generic.IReadOnlyDictionary<int, System.Delegate>;

namespace Digi.TankTracks.API.Client
{
    public enum GlobalMethods : int
    {
        GetDefinitions = 1,
        RegisterDefinitionsChanged = 2,
        NewTrackBuilder = 3,
        GetTrackIdFromBlockId = 4,
        GetTrackById = 5,
        GetAllTrackIds = 6,
        DeleteTrack = 7,
        GetTIWAmountForVehicle = 8,
        RemoveTIWForVehicle = 9,
        RegisterTrackCreated = 10,
        RegisterTrackRemoved = 11,
    }

    /// <summary>
    /// Client-mod API for tank tracks framework
    /// </summary>
    public class TankTracksAPI
    {
        public const long MessageId = 3208995513;

        /// <summary>
        /// Assigned if you call <see cref="UpdateDefinitions"/>, otherwise null.
        /// </summary>
        public Definitions Definitions { get; private set; } = null;

        /// <summary>
        /// True after the tank tracks framework responded.
        /// </summary>
        public bool Initialized { get; private set; } = false;

        readonly Action InitializedCallback;

        Func<byte[]> Del_GetDefinitions;
        Action<Action> Del_RegisterDefinitionsChanged;

        Func<IBuilderMethods> Del_NewTrackBuilder;
        Func<long, long> Del_GetTrackIdFromBlockId;
        Func<long, ITrackMethods> Del_GetTrackById;
        Action<long, bool> Del_DeleteTrack;
        Action<Action<long>> Del_RegisterTrackCreated;
        Action<Action<long>> Del_RegisterTrackRemoved;

        Func<IMyCubeGrid, int> Del_GetTIWAmountForVehicle;
        Action<IMyCubeGrid> Del_RemoveTIWForVehicle;

        /// <summary>
        /// Create in session constructor or LoadData(), no later.<br/>
        /// <paramref name="initialized"/> is optional and gets called when tank tracks framework responds.
        /// </summary>
        public TankTracksAPI(Action initialized = null)
        {
            if(MyAPIGateway.Utilities == null)
                MyAPIGateway.Utilities = MyAPIUtilities.Static;

            InitializedCallback = initialized;

            MyAPIGateway.Utilities.RegisterMessageHandler(MessageId, APIMessageReceived);
        }

        public void UnloadData()
        {
            MyAPIGateway.Utilities.UnregisterMessageHandler(MessageId, APIMessageReceived);
        }

        void APIMessageReceived(object data)
        {
            var methods = data as IGlobalMethods;
            if(methods != null)
            {
                APITools.Assign(methods, ref Del_GetDefinitions, (int)GlobalMethods.GetDefinitions);
                APITools.Assign(methods, ref Del_RegisterDefinitionsChanged, (int)GlobalMethods.RegisterDefinitionsChanged);

                APITools.Assign(methods, ref Del_NewTrackBuilder, (int)GlobalMethods.NewTrackBuilder);
                APITools.Assign(methods, ref Del_GetTrackIdFromBlockId, (int)GlobalMethods.GetTrackIdFromBlockId);
                APITools.Assign(methods, ref Del_GetTrackById, (int)GlobalMethods.GetTrackById);
                APITools.Assign(methods, ref Del_DeleteTrack, (int)GlobalMethods.DeleteTrack);
                APITools.Assign(methods, ref Del_RegisterTrackCreated, (int)GlobalMethods.RegisterTrackCreated);
                APITools.Assign(methods, ref Del_RegisterTrackRemoved, (int)GlobalMethods.RegisterTrackRemoved);

                APITools.Assign(methods, ref Del_GetTIWAmountForVehicle, (int)GlobalMethods.GetTIWAmountForVehicle);
                APITools.Assign(methods, ref Del_RemoveTIWForVehicle, (int)GlobalMethods.RemoveTIWForVehicle);

                Initialized = true;
                InitializedCallback?.Invoke();
            }
        }

        /// <summary>
        /// Heavy call, don't use if you don't need definitions.
        /// Also use it only once unless you know for sure you need it updated (like for <see cref="RegisterDefinitionsChanged(Action)"/>).
        /// </summary>
        public void UpdateDefinitions()
        {
            if(!Initialized)
                throw new Exception("API not ready yet!");

            byte[] bytes = Del_GetDefinitions.Invoke();
            if(bytes == null)
            {
                //throw new Exception("unknown state, got null byte array");
                return; // used for testing API
            }

            var deserialized = MyAPIGateway.Utilities.SerializeFromBinary<SerializedDefinitions>(bytes);
            if(deserialized == null)
                throw new Exception("unknown state, got null from deserialize");

            Definitions = new Definitions(deserialized);
        }

        /// <summary>
        /// The given callback will be invoked whenever definitions change during gameplay.<br/>
        /// It does not automatically call <see cref="UpdateDefinitions"/>.<br/>
        /// Currently they can only change in offline worlds from a chat command to aid tweaking.<br/>
        /// </summary>
        public void RegisterDefinitionsChanged(Action callback)
        {
            if(!Initialized)
                throw new Exception("API not ready yet!");

            Del_RegisterDefinitionsChanged.Invoke(callback);
        }

        /// <summary>
        /// Creates a builder where you can add blocks and finalize into a track.<br/>
        /// This builder only exists on local machine.<br/>
        /// Once finished and the track is created, that track will be synchronized to everyone and saved to primary block.<br/>
        /// </summary>
        public TrackBuilderWrapper NewTrackBuilder()
        {
            if(!Initialized)
                throw new Exception("API not ready yet!");

            return new TrackBuilderWrapper(this, Del_NewTrackBuilder.Invoke());
        }

        /// <summary>
        /// Gets track ID for any block entityId that is part of that track.
        /// </summary>
        public long GetTrackIdFromBlockId(long blockEntityId)
        {
            if(!Initialized)
                throw new Exception("API not ready yet!");

            return Del_GetTrackIdFromBlockId.Invoke(blockEntityId);
        }

        /// <summary>
        /// Allocates an instance of a track wrapper which links it to the track on the framework mod.
        /// </summary>
        public TrackWrapper GetTrackById(long trackId)
        {
            if(!Initialized)
                throw new Exception("API not ready yet!");

            ITrackMethods methods = Del_GetTrackById.Invoke(trackId);
            if(methods != null)
                return new TrackWrapper(this, methods);
            else
                return null;
        }

        /// <summary>
        /// Removes the specified track id (which is its primary block entityId).<br/>
        /// Automatically synchronized to everyone and remove from the block storage.
        /// </summary>
        public void DeleteTrack(long trackId, bool playSound = true)
        {
            if(!Initialized)
                throw new Exception("API not ready yet!");

            Del_DeleteTrack.Invoke(trackId, playSound);
        }

        /// <summary>
        /// Gets how many Tracks-In-Waiting there are for a vehicle.<br />
        /// <paramref name="grid"/> can be any grid from the vehicle, it will check all mechanically connected grids.
        /// </summary>
        public int GetTIWAmountForVehicle(IMyCubeGrid grid) => Del_GetTIWAmountForVehicle.Invoke(grid);

        /// <summary>
        /// Gets how many Tracks-In-Waiting there are for a vehicle.<br />
        /// <paramref name="grid"/> can be any grid from the vehicle, it will check all mechanically connected grids.
        /// </summary>
        public void RemoveTIWForVehicle(IMyCubeGrid grid) => Del_RemoveTIWForVehicle(grid);
    }

    internal static class APITools
    {
        internal static void Assign<T>(IReadOnlyDictionary<int, Delegate> methods, ref T field, int id) where T : class
        {
            Delegate del;
            if(!methods.TryGetValue(id, out del))
                throw new Exception($"Missing API method: {methods.GetType().Name}#{id}");

            field = del as T;
            if(field == null)
                throw new Exception($"API for {methods.GetType().Name}#{id} has wrong type, expected: {typeof(T)}; got: {del.GetType()}");
        }
    }
}
