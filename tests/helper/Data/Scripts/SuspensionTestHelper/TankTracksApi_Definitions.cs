using System.Collections.Generic;
using ProtoBuf;
using Sandbox.ModAPI;
using VRage.Game;
using VRage.ObjectBuilders;
using VRageMath;

namespace Digi.TankTracks.API
{
    [ProtoContract(UseProtoMembersOnly = true)]
    public class SerializedDefinitions
    {
        [ProtoMember(1)]
        public List<KeyValuePair<string, TrackDesignDefinition>> Designs;

        [ProtoMember(2)]
        public List<KeyValuePair<string, TrackDefinition>> Tracks;

        [ProtoMember(3)]
        public List<KeyValuePair<SerializableDefinitionId, List<string>>> Blocks;

        [ProtoMember(4)]
        public List<KeyValuePair<SerializableDefinitionId, WheelOverride>> WheelOverrides;

        public SerializedDefinitions() { } // required for deserialization
    }

    public partial class Definitions
    {
        /// <summary>
        /// Design definitions by Id.
        /// </summary>
        public readonly IReadOnlyDictionary<string, TrackDesignDefinition> Designs;

        /// <summary>
        /// Track definitions by Id.
        /// </summary>
        public readonly IReadOnlyDictionary<string, TrackDefinition> Tracks;

        /// <summary>
        /// Block IDs that support tracks and the associated track definition ids.
        /// </summary>
        public readonly IReadOnlyDictionary<MyDefinitionId, List<TrackDefinition>> Blocks;

        /// <summary>
        /// Special overrides for wheel blocks, mainly for when you don't want to modify the model.
        /// </summary>
        public readonly IReadOnlyDictionary<MyDefinitionId, WheelOverride> WheelOverrides;

        public Definitions(SerializedDefinitions deserialized)
        {
            var designs = new Dictionary<string, TrackDesignDefinition>(deserialized.Designs?.Count ?? 0);
            var tracks = new Dictionary<string, TrackDefinition>(deserialized.Tracks?.Count ?? 0);
            var blocks = new Dictionary<MyDefinitionId, List<TrackDefinition>>(deserialized.Blocks?.Count ?? 0, MyDefinitionId.Comparer);
            var wheels = new Dictionary<MyDefinitionId, WheelOverride>(deserialized.WheelOverrides?.Count ?? 0, MyDefinitionId.Comparer);

            var modToContext = new Dictionary<string, MyModContext>();
            foreach(var mod in MyAPIGateway.Session.Mods)
            {
                modToContext[mod.Name] = (MyModContext)mod.GetModContext();
            }

            if(deserialized.Designs != null)
            {
                foreach(var kv in deserialized.Designs)
                {
                    var def = kv.Value;

                    if(def.ModId != null)
                    {
                        def.ModContext = modToContext.GetValueOrDefault(def.ModId);
                    }

                    designs[kv.Key] = kv.Value;
                }
            }

            if(deserialized.Tracks != null)
            {
                foreach(var kv in deserialized.Tracks)
                {
                    var def = kv.Value;

                    if(def.ModId != null)
                    {
                        def.ModContext = modToContext.GetValueOrDefault(def.ModId);
                        def.DesignDefinition = designs.GetValueOrDefault(def.Design);
                    }

                    tracks[kv.Key] = kv.Value;
                }
            }

            if(deserialized.Blocks != null)
            {
                foreach(var kv in deserialized.Blocks)
                {
                    var idList = kv.Value;
                    var defList = new List<TrackDefinition>(idList.Count);

                    foreach(string id in idList)
                    {
                        TrackDefinition def = tracks.GetValueOrDefault(id);
                        if(def != null)
                            defList.Add(def);
                    }

                    blocks[kv.Key] = defList;
                }
            }

            if(deserialized.WheelOverrides != null)
            {
                foreach(var kv in deserialized.WheelOverrides)
                {
                    var wo = kv.Value;

                    if(wo.ModId != null)
                    {
                        wo.ModContext = modToContext.GetValueOrDefault(wo.ModId);
                    }

                    wheels[kv.Key] = wo;
                }
            }

            Designs = designs;
            Tracks = tracks;
            Blocks = blocks;
            WheelOverrides = wheels;
        }
    }

    // NOTE: avoiding setting defaults here because of issues with deserialization

    [ProtoContract(UseProtoMembersOnly = true)]
    public partial class TrackDesignDefinition
    {
        /// <summary>
        /// The identifier that is used to look it up.
        /// </summary>
        [ProtoMember(1)]
        public string Id;

        [ProtoIgnore]
        public MyModContext ModContext;

        [ProtoMember(2)]
        public string ModId;

        [ProtoMember(3)]
        public string DisplayName;

        [ProtoMember(4)]
        public string Icon;

        public TrackDesignDefinition() { } // required for deserialization
    }

    [ProtoContract(UseProtoMembersOnly = true)]
    public partial class TrackDefinition
    {
        /// <summary>
        /// The identifier that is used to look it up.
        /// </summary>
        [ProtoMember(1)]
        public string Id;

        [ProtoIgnore]
        public MyModContext ModContext;

        [ProtoMember(2)]
        public string ModId;

        [ProtoMember(3)]
        public string Design;

        [ProtoIgnore]
        public TrackDesignDefinition DesignDefinition;


        [ProtoMember(10)]
        public string SegmentModel;

        /// <summary>
        /// If track_pivot is not found, this can be used to define the distance between center and one of the rotation pivots.
        /// </summary>
        [ProtoMember(11)]
        public float? SegmentPivotDistance;

        /// <summary>
        /// Optional construction model
        /// </summary>
        [ProtoMember(12)]
        public string SegmentConstruction;

        [ProtoMember(13)]
        public Vector3 SegmentScale;

        [ProtoMember(14)]
        public Vector3 SegmentOffset;

        [ProtoMember(15)]
        public bool SegmentFlip;


        /// <summary>
        /// Only for static rollers
        /// </summary>
        [ProtoMember(20)]
        public string RotatePart;

        /// <summary>
        /// Only for static rollers
        /// </summary>
        [ProtoMember(21)]
        public bool AllowOnRotors;

        [ProtoMember(22)]
        public bool GroundCollide;


        [ProtoMember(30)]
        public string DestroyParticle;

        [ProtoMember(31)]
        public float? DestroyParticleScale;

        [ProtoMember(32)]
        public string DestroySound;


        [ProtoMember(40)]
        public string ReplaceWheelModel;

        [ProtoMember(41)]
        public string ReplaceWheelModelConstruction;


        /// <summary>
        /// (Automatically filled when loading model)<br/>
        /// Distance between pivots on the model.
        /// </summary>
        [ProtoMember(100)]
        public float LinkDistance;

        /// <summary>
        /// (Automatically filled when loading model)<br/>
        /// Fake collider box used for debris.
        /// </summary>
        [ProtoMember(101)]
        public BoundingBox Collider;

        public TrackDefinition() { } // required for deserialization
    }

    /// <summary>
    /// Niche use case for vanilla models
    /// </summary>
    [ProtoContract(UseProtoMembersOnly = true)]
    public partial class WheelOverride
    {
        [ProtoMember(1)]
        public string ModId;

        [ProtoIgnore]
        public MyModContext ModContext;

        [ProtoMember(10)]
        public float? WidthOverride;

        [ProtoMember(11)]
        public float? OutOffset;

        [ProtoMember(12)]
        public float? RadiusOverride;

        public WheelOverride() { } // required for deserialization
    }

    public enum State
    {
        /// <summary>
        /// Operation accepted.
        /// </summary>
        Ok,

        /// <summary>
        /// Failed but it's waitable (suspension wheel missing, etc), refer to output message for details.
        /// </summary>
        Wait,

        /// <summary>
        /// Operation failed because of rules, refer to output message for details.
        /// </summary>
        Invalid,
    }
}