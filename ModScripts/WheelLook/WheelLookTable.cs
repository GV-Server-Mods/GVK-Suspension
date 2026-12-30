using System;
using System.Collections.Generic;
using System.IO;

namespace GVK.WheelLook
{
    /// <summary>
    /// The looks a player can pick and the wheels that have them: every 1x1 to 5x5 tire on both grid sizes.
    /// A look's model is Models\[Small]Wheel[look][size][mirrored].mwm.
    /// </summary>
    public class WheelLookTable
    {
        public const byte STOCK = 0;

        // A look's place in this list is saved on suspensions: add at the end, never reorder or remove
        public static readonly string[] NAMES = { "Stock", "Baserunner", "LAV", "Mecanum", "Monster" };

        private static readonly string[] SIZES = { "1x1", "2x2", "3x3", "5x5" };

        private readonly Dictionary<string, string[]> _models = new Dictionary<string, string[]>();

        public WheelLookTable(string modPath)
        {
            foreach (var size in SIZES)
            {
                AddGrid(modPath, "", size);
                AddGrid(modPath, "Small", size);
            }
        }

        // Keen's names: RealWheel is the 3x3, Mirrored has a capital only on the 2x2, and its plain wheel is the right-hand one, as ours is
        private void AddGrid(string modPath, string grid, string size)
        {
            string wheel = grid + "RealWheel" + (size == "3x3" ? "" : size);
            string mirrored = wheel + (size == "2x2" ? "Mirrored" : "mirrored");
            string[] right = Models(modPath, grid, size);
            string[] left = Models(modPath, grid, size + "mirrored");
            _models[wheel] = right;
            _models[mirrored] = left;
            _models["Offroad" + wheel] = right;
            _models["Offroad" + mirrored] = left;
        }

        private static string[] Models(string modPath, string grid, string size)
        {
            var models = new string[NAMES.Length];
            for (int look = STOCK + 1; look < NAMES.Length; look++)
                models[look] = modPath + @"\Models\" + grid + "Wheel" + NAMES[look] + size + ".mwm";
            return models;
        }

        /// <summary>A wheel's model per look (null for Stock), or null when that wheel has no looks.</summary>
        public string[] ModelsFor(string wheelSubtype)
        {
            string[] models;
            return _models.TryGetValue(wheelSubtype, out models) ? models : null;
        }

        /// <summary>
        /// Compares full paths: Pulsar's native Linux build gives scripts one model as Models/x, Models\x or /home/x (#981).
        /// </summary>
        public static bool SameModel(string a, string b)
        {
            if (string.Equals(a, b, StringComparison.OrdinalIgnoreCase))
                return true;
            return !string.IsNullOrEmpty(a) && !string.IsNullOrEmpty(b)
                && string.Equals(Path.GetFullPath(a), Path.GetFullPath(b), StringComparison.OrdinalIgnoreCase);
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
