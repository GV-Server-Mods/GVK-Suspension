using System;
using System.Collections.Generic;
using Sandbox.ModAPI;

namespace GVK.WheelLook
{
    /// <summary>
    /// The three Tank Tracks (Workshop 3208995513) API calls this mod needs. Digi's own client class keeps the
    /// track created and removed calls private, so this reads them from the same message.
    /// </summary>
    public class TankTracksLink
    {
        private const long MESSAGE_ID = 3208995513;

        // Keys of the framework's GlobalMethods enum (its API/TankTracksAPI.cs)
        private const int GET_TRACK_ID = 4;
        private const int ON_TRACK_CREATED = 10;
        private const int ON_TRACK_REMOVED = 11;

        private readonly Action<long> _created;
        private readonly Action<long> _removed;
        private Func<long, long> _getTrackId;

        /// <summary>Create it in LoadData: the framework sends its API once, while the session loads.</summary>
        public TankTracksLink(Action<long> created, Action<long> removed)
        {
            _created = created;
            _removed = removed;
            MyAPIGateway.Utilities.RegisterMessageHandler(MESSAGE_ID, OnMessage);
        }

        public void Close()
        {
            MyAPIGateway.Utilities.UnregisterMessageHandler(MESSAGE_ID, OnMessage);
            _getTrackId = null;
        }

        /// <summary>Whether a track runs over this suspension; false when Tank Tracks isn't loaded.</summary>
        public bool IsOnTrack(long suspensionId)
        {
            return _getTrackId != null && _getTrackId(suspensionId) != 0;
        }

        private void OnMessage(object data)
        {
            var methods = data as IReadOnlyDictionary<int, Delegate>;
            if (methods == null || _getTrackId != null)
                return;

            Delegate method;
            if (methods.TryGetValue(GET_TRACK_ID, out method))
                _getTrackId = method as Func<long, long>;
            if (methods.TryGetValue(ON_TRACK_CREATED, out method))
                (method as Action<Action<long>>)?.Invoke(_created);
            if (methods.TryGetValue(ON_TRACK_REMOVED, out method))
                (method as Action<Action<long>>)?.Invoke(_removed);
        }
    }
}
