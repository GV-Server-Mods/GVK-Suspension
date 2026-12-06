using System;
using System.Collections.Generic;
using VRage;
using VRage.Collections;
using VRage.Game.ModAPI;
using IBuilderMethods = System.Collections.Generic.IReadOnlyDictionary<int, System.Delegate>;

namespace Digi.TankTracks.API.Client
{
    public enum BuilderMethods : int
    {
        AddBlock = 1,
        RemoveBlock = 2,
        Finish = 3,
        Cancel = 4,
        GetDesignIds = 5,
    }

    /// <summary>
    /// Instantiate using <see cref="TankTracksAPI.NewTrackBuilder"/>
    /// </summary>
    public class TrackBuilderWrapper
    {
        /// <summary>
        /// If this is true you should throw away this object.
        /// </summary>
        public bool Discard { get; private set; }

        Func<IMyCubeBlock, MyTuple<int, string>> Del_AddBlock;
        Action<IMyCubeBlock> Del_RemoveBlock;
        Func<string, bool, MyTuple<bool, long, string>> Del_Finish;
        Action Del_Cancel;
        Func<ListReader<string>> Del_GetDesignIds;

        readonly IBuilderMethods ModObject;

        public readonly HashSetReader<IMyCubeBlock> Blocks;

        HashSet<IMyCubeBlock> BlocksSet = new HashSet<IMyCubeBlock>();

        readonly TankTracksAPI API;

        /// <summary>
        /// Instantiate using <see cref="TankTracksAPI.NewTrackBuilder"/> instead.
        /// </summary> 
        public TrackBuilderWrapper(TankTracksAPI api, IBuilderMethods modObject)
        {
            API = api;
            ModObject = modObject;
            Blocks = BlocksSet;

            APITools.Assign(modObject, ref Del_AddBlock, (int)BuilderMethods.AddBlock);
            APITools.Assign(modObject, ref Del_RemoveBlock, (int)BuilderMethods.RemoveBlock);
            APITools.Assign(modObject, ref Del_Finish, (int)BuilderMethods.Finish);
            APITools.Assign(modObject, ref Del_Cancel, (int)BuilderMethods.Cancel);
            APITools.Assign(modObject, ref Del_GetDesignIds, (int)BuilderMethods.GetDesignIds);
        }

        public State AddBlock(IMyCubeBlock block, out string message)
        {
            if(Discard)
                throw new Exception($"Can't continue using {nameof(TrackBuilderWrapper)} after it was finished or cancelled.");

            MyTuple<int, string> result = Del_AddBlock.Invoke(block);

            message = result.Item2;

            State state = (State)result.Item1;
            if(state == State.Ok)
                BlocksSet.Add(block);

            return state;
        }

        public void RemoveBlock(IMyCubeBlock block)
        {
            if(Discard)
                throw new Exception($"Can't continue using {nameof(TrackBuilderWrapper)} after it was finished or cancelled.");

            Del_RemoveBlock(block);
            BlocksSet.Remove(block);
        }

        /// <summary>
        /// Get design definition IDs that are supported by all the added blocks so far.
        /// </summary>
        public ListReader<string> GetSupportedDesigns()
        {
            return Del_GetDesignIds.Invoke();
        }

        /// <summary>
        /// Finalize and add the track. Automatically synchronized to everyone.<br/>
        /// After calling this you need to dispose of this instance, create a new one if you wish to build another track.
        /// </summary>
        /// <param name="design">Track design chosen for this. Leave null to use first found.</param>
        /// <param name="trackId">The track id to be looked up if needed</param>
        /// <param name="message">This will have details if the method returned false</param>
        /// <param name="playSound">wether to play the sound of the track being built</param>
        /// <returns>true if succeeded</returns>
        /// <exception cref="Exception">if builder was already finished or cancelled</exception>
        public bool Finish(string design, out long trackId, out string message, bool playSound = true)
        {
            if(Discard)
                throw new Exception($"Can't continue using {nameof(TrackBuilderWrapper)} after it was finished or cancelled.");

            Discard = true;

            MyTuple<bool, long, string> result = Del_Finish.Invoke(design, playSound);
            trackId = result.Item2;
            message = result.Item3;
            return result.Item1;
        }

        /// <summary>
        /// Mark as done without adding.<br/>
        /// After calling this you need to dispose of this instance, create a new one if you wish to build another track.
        /// </summary>
        /// <exception cref="Exception">if builder was already finished or cancelled</exception>
        public void Cancel()
        {
            if(Discard)
                throw new Exception($"Can't continue using {nameof(TrackBuilderWrapper)} after it was finished or cancelled.");

            Discard = true;
            Del_Cancel.Invoke();
        }
    }
}
