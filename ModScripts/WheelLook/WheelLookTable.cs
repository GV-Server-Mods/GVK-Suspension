using System;
using System.Collections.Generic;

namespace GVK.WheelLook
{
    /// <summary>
    /// The looks a player can pick and the wheels that have them. A look's model is
    /// Models\Wheel[look][size].mwm, so a new size needs its models and a line in SIZES.
    /// </summary>
    public class WheelLookTable
    {
        public const byte STOCK = 0;

        // A look's place in this list is saved on suspensions: add at the end, never reorder or remove
        public static readonly string[] NAMES = { "Stock", "Baserunner", "LAV", "Mecanum" };

        // Wheel subtype -> size part of the model name. Keen's plain wheel is the right-hand one, and so is ours
        private static readonly Dictionary<string, string> SIZES = new Dictionary<string, string>
        {
            { "RealWheel2x2", "2x2" },
            { "RealWheel2x2Mirrored", "2x2mirrored" },
            { "OffroadRealWheel2x2", "2x2" },
            { "OffroadRealWheel2x2Mirrored", "2x2mirrored" },
            { "RealWheel", "3x3" },
            { "RealWheelmirrored", "3x3mirrored" },
            { "OffroadRealWheel", "3x3" },
            { "OffroadRealWheelmirrored", "3x3mirrored" },
            { "RealWheel5x5", "5x5" },
            { "RealWheel5x5mirrored", "5x5mirrored" },
            { "OffroadRealWheel5x5", "5x5" },
            { "OffroadRealWheel5x5mirrored", "5x5mirrored" }
        };

        private readonly Dictionary<string, string[]> _models = new Dictionary<string, string[]>();

        public WheelLookTable(string modPath)
        {
            foreach (var size in SIZES)
            {
                var models = new string[NAMES.Length];
                for (int look = STOCK + 1; look < NAMES.Length; look++)
                    models[look] = modPath + @"\Models\Wheel" + NAMES[look] + size.Value + ".mwm";
                _models[size.Key] = models;
            }
        }

        /// <summary>A wheel's model per look (null for Stock), or null when that wheel has no looks.</summary>
        public string[] ModelsFor(string wheelSubtype)
        {
            string[] models;
            return _models.TryGetValue(wheelSubtype, out models) ? models : null;
        }

        public static bool SameModel(string a, string b)
        {
            return string.Equals(a, b, StringComparison.OrdinalIgnoreCase);
        }

        public static bool IsLookModel(string[] models, string model)
        {
            for (int look = STOCK + 1; look < models.Length; look++)
            {
                if (SameModel(models[look], model))
                    return true;
            }
            return false;
        }
    }
}
