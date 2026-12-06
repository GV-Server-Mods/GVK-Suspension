using System;
using VRage.Collections;
using VRage.Game.ModAPI;
using ITrackMethods = System.Collections.Generic.IReadOnlyDictionary<int, System.Delegate>;

namespace Digi.TankTracks.API.Client
{
    // Reminder to not change the IDs for backwards compat.
    public enum TrackMethods : int
    {
        GetId = 1,
        GetAllBlocks = 2,
        GetDefId = 3,
        GetBaseBlocks = 4,
    }

    /// <summary>
    /// Retrieve instances using methods from <see cref="TankTracksAPI"/>
    /// </summary>
    public class TrackWrapper
    {
        /// <summary>
        /// Track instance unique ID.
        /// </summary>
        public readonly long Id;

        /// <summary>
        /// Definition name for this track.<br/>
        /// Has a value regardless of <see cref="TankTracksAPI.UpdateDefinitions()"/>.
        /// </summary>
        public readonly string DefinitionId;

        /// <summary>
        /// It's null if <see cref="TankTracksAPI.UpdateDefinitions()"/> was not called.
        /// </summary>
        public readonly TrackDefinition Definition;

        Func<ListReader<IMyCubeBlock>> Del_GetAllBlocks;
        Func<ListReader<IMyCubeBlock>> Del_GetBaseBlocks;
        Func<long> Del_GetId;
        Func<string> Del_GetDefId;

        //readonly ITrackMethods ModObject;
        //readonly TankTracksAPI API;

        /// <summary>
        /// Retrieve instances using methods from <see cref="TankTracksAPI"/>
        /// </summary>
        public TrackWrapper(TankTracksAPI api, ITrackMethods modObject)
        {
            //API = api;
            //ModObject = modObject;

            APITools.Assign(modObject, ref Del_GetId, (int)TrackMethods.GetId);
            APITools.Assign(modObject, ref Del_GetDefId, (int)TrackMethods.GetDefId);
            APITools.Assign(modObject, ref Del_GetAllBlocks, (int)TrackMethods.GetAllBlocks);
            APITools.Assign(modObject, ref Del_GetBaseBlocks, (int)TrackMethods.GetBaseBlocks);

            Id = Del_GetId.Invoke();
            DefinitionId = Del_GetDefId.Invoke();

            if(api.Definitions != null && !api.Definitions.Tracks.TryGetValue(DefinitionId, out Definition))
                throw new Exception($"Couldn't find track definition '{DefinitionId}'");
        }

        /// <summary>
        /// Gets absolutely all the involved blocks, which includes suspension bases as well as suspension wheels from the same pair.
        /// </summary>
        /// <returns></returns>
        public ListReader<IMyCubeBlock> GetAllBlocks() => Del_GetAllBlocks.Invoke();

        /// <summary>
        /// Gets only the base blocks (suspension bases, rotors, static rollers).
        /// </summary>
        /// <returns></returns>
        public ListReader<IMyCubeBlock> GetBaseBlocks() => Del_GetBaseBlocks.Invoke();

        // still very much WIP...
    }
}
