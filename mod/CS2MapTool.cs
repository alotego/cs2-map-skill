// Remote-controlled map tool for the Cities: Skylines II editor. Reads ModsData/CS2MapTool/command.txt and answers in reply.txt.
// Never does anything on its own. Rows are tab separated; coordinates are game metres (x east, z north, map edge +-7168).
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Text;
using Colossal.Mathematics;
using Game;
using Game.Common;
using Game.Modding;
using Game.Net;
using Game.Notifications;
using Game.Prefabs;
using Game.Rendering;
using Game.Simulation;
using Game.Tools;
using Unity.Collections;
using Unity.Entities;
using Unity.Mathematics;
using UnityEngine;

namespace CS2MapTool
{
    public class Mod : IMod
    {
        public void OnLoad(UpdateSystem u)
        {
            u.UpdateBefore<CommandSystem, GenerateObjectsSystem>(SystemUpdatePhase.Modification1);
            u.UpdateAt<NameQueueSystem>(SystemUpdatePhase.UIUpdate);
        }
        public void OnDispose() { }
    }

    // SetCustomName needs EndFrameBarrier, which is only open during UIUpdate
    public partial class NameQueueSystem : Game.GameSystemBase
    {
        public static readonly Queue<KeyValuePair<Entity, string>> Queue_ = new Queue<KeyValuePair<Entity, string>>();
        protected override void OnUpdate()
        {
            if (Queue_.Count == 0) return; var ns = World.GetOrCreateSystemManaged<Game.UI.NameSystem>();
            while (Queue_.Count > 0) { var k = Queue_.Dequeue(); if (EntityManager.Exists(k.Key)) ns.SetCustomName(k.Key, k.Value); }
        }
    }

    public class CommandSystem : GameSystemBase
    {
        static readonly CultureInfo C = CultureInfo.InvariantCulture;
        string dir; float next; bool testGame; readonly List<Entity> defs = new List<Entity>();
        PrefabSystem prefabs; TerrainSystem terrain; WaterSystem water; SimulationSystem sim; CameraUpdateSystem cam;
        EntityQuery qNetPrefab, qNode, qEdge, qWater, qIcon, qTreePrefab, qTree;
        readonly Queue<string> treeQueue = new Queue<string>(); readonly Queue<string> tourQueue = new Queue<string>(); float tourNext; string tourShot; Dictionary<string, Entity> treePrefabs;
        Dictionary<string, Entity> netPrefabs;

        protected override void OnCreate()
        {
            base.OnCreate();
            dir = Path.Combine(Application.persistentDataPath, "ModsData", "CS2MapTool"); Directory.CreateDirectory(dir);
            prefabs = World.GetOrCreateSystemManaged<PrefabSystem>(); terrain = World.GetOrCreateSystemManaged<TerrainSystem>();
            water = World.GetOrCreateSystemManaged<WaterSystem>(); sim = World.GetOrCreateSystemManaged<SimulationSystem>(); cam = World.GetOrCreateSystemManaged<CameraUpdateSystem>();
            qNetPrefab = GetEntityQuery(ComponentType.ReadOnly<PrefabData>(), ComponentType.ReadOnly<NetGeometryData>());
            qNode = GetEntityQuery(ComponentType.ReadOnly<Node>(), ComponentType.ReadOnly<PrefabRef>(), ComponentType.Exclude<Deleted>(), ComponentType.Exclude<Temp>());
            qEdge = GetEntityQuery(ComponentType.ReadOnly<Edge>(), ComponentType.ReadOnly<Curve>(), ComponentType.ReadOnly<PrefabRef>(), ComponentType.Exclude<Deleted>(), ComponentType.Exclude<Temp>());
            qWater = GetEntityQuery(ComponentType.ReadOnly<Game.Simulation.WaterSourceData>(), ComponentType.ReadOnly<Game.Objects.Transform>(), ComponentType.Exclude<Deleted>(), ComponentType.Exclude<Temp>(), ComponentType.Exclude<PrefabData>());
            qIcon = GetEntityQuery(ComponentType.ReadOnly<Icon>(), ComponentType.ReadOnly<PrefabRef>(), ComponentType.Exclude<Deleted>(), ComponentType.Exclude<Temp>());
            qTreePrefab = GetEntityQuery(ComponentType.ReadOnly<PrefabData>(), ComponentType.ReadOnly<TreeData>(), ComponentType.ReadOnly<ObjectGeometryData>());
            qTree = GetEntityQuery(ComponentType.ReadOnly<Game.Objects.Tree>(), ComponentType.ReadOnly<PrefabRef>(), ComponentType.Exclude<Owner>(), ComponentType.Exclude<Deleted>(), ComponentType.Exclude<Temp>());
            File.WriteAllText(Path.Combine(dir, "start.txt"), "loaded " + DateTime.Now.ToString("s"));
        }

        protected override void OnUpdate()
        {
            if (defs.Count > 0) { foreach (var e in defs) if (EntityManager.Exists(e)) EntityManager.DestroyEntity(e); defs.Clear(); }
            if (testGame) AutosaveOff();
            Tour(); PlantTrees();
            if (UnityEngine.Time.realtimeSinceStartup < next) return;
            next = UnityEngine.Time.realtimeSinceStartup + 0.25f;
            string f = Path.Combine(dir, "command.txt"); if (!File.Exists(f)) return;
            string[] rows; try { rows = File.ReadAllLines(f, Encoding.UTF8); File.Delete(f); } catch (IOException) { return; }
            var res = new StringBuilder();
            foreach (var row in rows)
            {
                if (row.Trim().Length == 0) continue;
                try { res.AppendLine("> " + row); res.AppendLine(Run(row.Split('\t'))); }
                catch (Exception x) { res.AppendLine("ERROR " + x); break; }
            }
            res.AppendLine("DONE");
            string t = Path.Combine(dir, "reply.tmp"), s = Path.Combine(dir, "reply.txt"); File.WriteAllText(t, res.ToString(), Encoding.UTF8);
            if (File.Exists(s)) File.Delete(s); File.Move(t, s);
        }

        static float F(string s) => float.Parse(s, C);
        static string T(float v) => v.ToString("0.###", C);
        static string T(float3 v) => T(v.x) + "\t" + T(v.y) + "\t" + T(v.z);
        string PrefabName(Entity e) => EntityManager.Exists(e) && prefabs.TryGetPrefab<PrefabBase>(e, out var p) ? p.name : "?";
        string FilePath(string n) => Path.Combine(dir, n);

        string Run(string[] a)
        {
            EntityManager.CompleteAllTrackedJobs();
            switch (a[0])
            {
                case "newgame": return NewGame(a[1]);
                case "autosaveoff": return AutosaveOff();
                case "trains": return Trains(a[1]);
                case "maps": return Maps();
                case "loadmap": return LoadMap(a[1]);
                case "savemap": return SaveMap(a[1]);
                case "heightmap": return ImportHeight(a[1], false);
                case "worldmap": return ImportHeight(a[1], true);
                case "ping": return "pong " + DateTime.Now.ToString("s") + " speed " + T(sim.selectedSpeed);
                case "prefabs": return Prefabs();
                case "net": return BuildNet(File.ReadAllLines(FilePath(a[1]), Encoding.UTF8));
                case "dumpnet": return DumpNet(a[1]);
                case "clearnet": return a.Length > 1 && a[1].Length > 0 ? ClearNet(a[1] == "*" ? "" : a[1]) : "ERROR give part of a prefab name, or * for everything including power lines";
                case "icons": return Icons();
                case "waterdump": return WaterDump();
                case "wateradd": return WaterAdd(F(a[1]), F(a[2]), F(a[3]), F(a[4]));
                case "waterdel": return WaterDel(F(a[1]), F(a[2]), F(a[3]));
                case "waterset": return WaterSet(F(a[1]), F(a[2]), F(a[3]), F(a[4]));
                case "waterreset": water.Reset(); return "ok";
                case "measure": return Measure(a[1], a[2]);
                case "flow": return Flow(a[1], a[2]);
                case "sim": sim.selectedSpeed = F(a[1]); return "ok";
                case "watersim": water.WaterSimSpeed = (int)F(a[1]); return "ok";
                case "camera": return SetCamera(a);
                case "prereqs": return Prereqs();
                case "fertility": return Fertility(File.ReadAllLines(FilePath(a[1])));
                case "oreoil": return OreOil(File.ReadAllLines(FilePath(a[1])));
                case "outlist": return OutList();
                case "outprefabs": return OutPrefabs();
                case "outadd": return OutAdd(File.ReadAllLines(FilePath(a[1]), Encoding.UTF8));
                case "outname": return OutName(File.ReadAllLines(FilePath(a[1]), Encoding.UTF8));
                case "starttiles": return StartTiles(File.ReadAllLines(FilePath(a[1])));
                case "starttilelist": return StartTiles(null);
                case "sealevel": if (a.Length > 1) water.SeaLevel = F(a[1]); return "sea level " + T(water.SeaLevel);
                case "outdel": return a.Length > 1 && a[1].Length > 0 ? OutDel(a[1]) : "ERROR give a name as in outlist, or *";
                case "wind": return Wind(File.ReadAllLines(FilePath(a[1])));
                case "resources": return ResourceTotals();
                case "cleartrees": return ClearTrees(F(a[1]), F(a[2]), F(a[3]), F(a[4]), F(a[5]));
                case "roadnames": return RoadNames(File.ReadAllLines(FilePath(a[1]), Encoding.UTF8));
                case "status": return "trees queued " + treeQueue.Count + ", shots queued " + (tourQueue.Count + (tourShot != null ? 1 : 0)) + ", trees in map " + qTree.CalculateEntityCount() + ", fps " + T(1f / UnityEngine.Time.smoothDeltaTime);
                case "treelist": return TreeList();
                case "trees": foreach (var r in File.ReadAllLines(FilePath(a[1]), Encoding.UTF8)) if (r.Length > 0) treeQueue.Enqueue(r); return treeQueue.Count + " trees queued";
                case "treesdel": { int n = qTree.CalculateEntityCount(); treeQueue.Clear(); EntityManager.AddComponent<Deleted>(qTree); return n + " trees removed"; }
                case "tour": tourQueue.Clear(); foreach (var r in File.ReadAllLines(FilePath(a[1]), Encoding.UTF8)) if (r.Length > 0) tourQueue.Enqueue(r); return tourQueue.Count + " shots";
                case "components": return Components(F(a[1]), F(a[2]));
                default: return "ERROR unknown command";
            }
        }

        // 256x256 rows (south->north, west->east): fertility groundwater (0-10000)
        string Fertility(string[] rows)
        {
            var nr = World.GetOrCreateSystemManaged<NaturalResourceSystem>().GetData(false, out var d1); d1.Complete(); var gv = World.GetOrCreateSystemManaged<GroundWaterSystem>().GetData(false, out var d2); d2.Complete();
            if (rows.Length != nr.m_Buffer.Length || rows.Length != gv.m_Buffer.Length) return "ERROR row count " + rows.Length + " expected " + nr.m_Buffer.Length + "/" + gv.m_Buffer.Length; long b = 0, g = 0;
            for (int i = 0; i < rows.Length; i++)
            {
                var c = rows[i].Split('\t'); var n = nr.m_Buffer[i]; n.m_Fertility = new NaturalResourceAmount { m_Base = (ushort)F(c[0]) }; nr.m_Buffer[i] = n; short v = (short)F(c[1]); gv.m_Buffer[i] = new GroundWater { m_Amount = v, m_Max = v }; b += n.m_Fertility.m_Base; g += v;
            }
            var q = EntityManager.CreateEntityQuery(ComponentType.ReadWrite<Game.Areas.MapFeatureElement>()); int k = q.CalculateEntityCount(); EntityManager.AddComponent<Updated>(q); q.Dispose(); return "fertility " + b + " groundwater " + g + ", " + k + " tiles updated";
        }

        // 256x256 rows, same order: ore oil (0-10000)
        string OreOil(string[] rows)
        {
            var nr = World.GetOrCreateSystemManaged<NaturalResourceSystem>().GetData(false, out var d1); d1.Complete(); if (rows.Length != nr.m_Buffer.Length) return "ERROR row count " + rows.Length;
            for (int i = 0; i < rows.Length; i++) { var c = rows[i].Split('\t'); var n = nr.m_Buffer[i]; n.m_Ore = new NaturalResourceAmount { m_Base = (ushort)F(c[0]) }; n.m_Oil = new NaturalResourceAmount { m_Base = (ushort)F(c[1]) }; nr.m_Buffer[i] = n; }
            var q = EntityManager.CreateEntityQuery(ComponentType.ReadWrite<Game.Areas.MapFeatureElement>()); int k = q.CalculateEntityCount(); EntityManager.AddComponent<Updated>(q); q.Dispose(); return ResourceTotals() + ", " + k + " tiles updated";
        }

        string ResourceTotals()
        {
            var nr = World.GetOrCreateSystemManaged<NaturalResourceSystem>().GetData(true, out var d1); d1.Complete(); long b = 0, m = 0, o = 0, f = 0; for (int i = 0; i < nr.m_Buffer.Length; i++) { var n = nr.m_Buffer[i]; b += n.m_Fertility.m_Base; m += n.m_Ore.m_Base; o += n.m_Oil.m_Base; f += n.m_Fish.m_Base; }
            return "km2: fertile " + T(b * .3136f / 1e6f) + " ore " + T(m * .3136f / 1e6f) + " oil " + T(o * .3136f / 1e6f) + " fish " + T(f * .3136f / 1e6f);
        }

        EntityQuery QUt() => EntityManager.CreateEntityQuery(new EntityQueryDesc { All = new[] { ComponentType.ReadOnly<Game.Objects.Transform>(), ComponentType.ReadOnly<PrefabRef>() }, Any = new[] { ComponentType.ReadOnly<Game.Objects.OutsideConnection>(), ComponentType.ReadOnly<Game.Objects.ElectricityOutsideConnection>(), ComponentType.ReadOnly<Game.Objects.WaterPipeOutsideConnection>() }, None = new[] { ComponentType.ReadOnly<Deleted>(), ComponentType.ReadOnly<Temp>() } });

        string OutList()
        {
            var ns = World.GetOrCreateSystemManaged<Game.UI.NameSystem>(); var hd = terrain.GetHeightData(true); var s = new StringBuilder(); var q = QUt(); foreach (var e in q.ToEntityArray(Allocator.Temp))
            {
                var t = EntityManager.GetComponentData<Game.Objects.Transform>(e); ns.TryGetCustomName(e, out var n); var f = math.mul(t.m_Rotation, new float3(0, 0, 1));
                s.AppendLine(e.Index + "\t" + PrefabName(EntityManager.GetComponentData<PrefabRef>(e).m_Prefab) + "\t" + T(t.m_Position) + "\tabove ground\t" + T(t.m_Position.y - TerrainUtils.SampleHeight(ref hd, t.m_Position)) + "\tdir\t" + T(f.x) + " " + T(f.z) + "\towner\t" + EntityManager.HasComponent<Owner>(e) + "\tpower\t" + EntityManager.HasComponent<Game.Objects.ElectricityOutsideConnection>(e) + "\tname\t" + n);
            }
            q.Dispose(); return s.ToString();
        }

        string OutPrefabs()
        {
            var s = new StringBuilder(); var q = EntityManager.CreateEntityQuery(ComponentType.ReadOnly<PrefabData>(), ComponentType.ReadOnly<OutsideConnectionData>());
            foreach (var e in q.ToEntityArray(Allocator.Temp)) { var o = EntityManager.GetComponentData<OutsideConnectionData>(e); s.AppendLine(PrefabName(e) + "\t" + o.m_Type + "\tremoteness\t" + T(o.m_Remoteness) + (EntityManager.HasComponent<PlaceableObjectData>(e) ? "\toffset\t" + T(EntityManager.GetComponentData<PlaceableObjectData>(e).m_PlacementOffset) + "\t" + EntityManager.GetComponentData<PlaceableObjectData>(e).m_Flags : "")); }
            q.Dispose(); return s.ToString();
        }

        // row: prefab x z name  (x or z exactly on the map edge)
        string OutAdd(string[] rows)
        {
            var pf = new Dictionary<string, Entity>(); var q = EntityManager.CreateEntityQuery(ComponentType.ReadOnly<PrefabData>(), ComponentType.ReadOnly<OutsideConnectionData>()); foreach (var e in q.ToEntityArray(Allocator.Temp)) pf[PrefabName(e)] = e; q.Dispose();
            var hd = terrain.GetHeightData(true); var b = TerrainUtils.GetBounds(ref hd); var rnd = new Unity.Mathematics.Random(99); int k = 0; var arch = EntityManager.CreateArchetype(ComponentType.ReadWrite<CreationDefinition>(), ComponentType.ReadWrite<ObjectDefinition>(), ComponentType.ReadWrite<Updated>(), ComponentType.ReadWrite<Deleted>());
            foreach (var r in rows)
            {
                var c = r.Split('\t'); if (c.Length < 3) continue; if (!pf.TryGetValue(c[0], out var p0)) return "ERROR unknown " + c[0]; var p = new float3(F(c[1]), 0, F(c[2])); var res = new float3(0);
                if (p.x <= -7167) { p.x = b.min.x; res.x = -1; } if (p.x >= 7167) { p.x = b.max.x; res.x = 1; } if (p.z <= -7167) { p.z = b.min.z; res.z = -1; } if (p.z >= 7167) { p.z = b.max.z; res.z = 1; }
                if (math.lengthsq(res) == 0) return "ERROR not on the map edge " + r; p.y = TerrainUtils.SampleHeight(ref hd, p); if (EntityManager.HasComponent<PlaceableObjectData>(p0)) p.y += EntityManager.GetComponentData<PlaceableObjectData>(p0).m_PlacementOffset.y;
                var rot = quaternion.LookRotationSafe(res, math.up()); var d = EntityManager.CreateEntity(arch);
                EntityManager.SetComponentData(d, new CreationDefinition { m_Prefab = p0, m_Flags = CreationFlags.Permanent, m_RandomSeed = rnd.NextInt() });
                EntityManager.SetComponentData(d, new ObjectDefinition { m_ParentMesh = -1, m_Position = p, m_LocalPosition = p, m_Rotation = rot, m_LocalRotation = rot, m_Scale = 1f, m_Intensity = 1f, m_Probability = 100, m_PrefabSubIndex = -1 }); k++;
            }
            return k + " connections ordered, edge " + T(b.min) + " .. " + T(b.max);
        }

        string OutName(string[] rows)
        {
            var q = QUt(); var es = q.ToEntityArray(Allocator.Temp); q.Dispose(); int k = 0; foreach (var r in rows) { var c = r.Split('\t'); if (c.Length < 4) continue; foreach (var e in es) if (PrefabName(EntityManager.GetComponentData<PrefabRef>(e).m_Prefab) == c[0] && math.distance(EntityManager.GetComponentData<Game.Objects.Transform>(e).m_Position.xz, new float2(F(c[1]), F(c[2]))) < 5) { NameQueueSystem.Queue_.Enqueue(new KeyValuePair<Entity, string>(e, c[3])); k++; } }
            return k + " names";
        }

        // row: x z (tile centre), exactly 9 rows; null = list only
        // removes free outside connection objects (air); connections that belong to roads or rail have an owner and stay
        string OutDel(string name)
        {
            var ns = World.GetOrCreateSystemManaged<Game.UI.NameSystem>(); var q = QUt(); int k = 0;
            foreach (var e in q.ToEntityArray(Allocator.Temp)) { if (EntityManager.HasComponent<Owner>(e) || EntityManager.HasComponent<Node>(e)) continue; if (name != "*" && ns.GetRenderedLabelName(e) != name) continue; EntityManager.AddComponent<Deleted>(e); k++; }
            q.Dispose(); return k + " connections removed";
        }

        string StartTiles(string[] rows)
        {
            var st = World.GetOrCreateSystemManaged<Game.Areas.MapTileSystem>().GetStartTiles(); var q = EntityManager.CreateEntityQuery(ComponentType.ReadOnly<Game.Areas.MapTile>(), ComponentType.ReadOnly<Game.Areas.Geometry>(), ComponentType.Exclude<Deleted>(), ComponentType.Exclude<Temp>()); var es = q.ToEntityArray(Allocator.Temp); q.Dispose(); var s = new StringBuilder();
            if (rows != null)
            {
                var nya = new List<Entity>(); foreach (var r in rows) { var c = r.Split('\t'); if (c.Length < 2) continue; foreach (var e in es) if (math.distance(EntityManager.GetComponentData<Game.Areas.Geometry>(e).m_CenterPosition.xz, new float2(F(c[0]), F(c[1]))) < 50) nya.Add(e); }
                if (nya.Count != 9) return "ERROR found " + nya.Count + " tiles, nothing changed (need 9)"; st.Clear(); foreach (var e in nya) st.Add(e);
            }
            foreach (var e in st) { s.Append(T(EntityManager.GetComponentData<Game.Areas.Geometry>(e).m_CenterPosition)); foreach (var f in EntityManager.GetBuffer<Game.Areas.MapFeatureElement>(e, true)) s.Append("\t" + T(f.m_Amount)); s.Append("\tNative " + EntityManager.HasComponent<Native>(e) + "\n"); }
            return es.Length + " tiles, start " + st.Length + "\n" + s;
        }

        string Wind(string[] rows)
        {
            var ws = World.GetOrCreateSystemManaged<WindSystem>(); var m = ws.GetMap(true, out var d); d.Complete(); var s = new StringBuilder("base wind " + World.GetOrCreateSystemManaged<WindSimulationSystem>().constantWind + "\n");
            foreach (var r in rows) { var c = r.Split('\t'); if (c.Length < 2) continue; var w = WindSystem.GetWind(new float3(F(c[0]), 0, F(c[1])), m).m_Wind; s.AppendLine(c[0] + "\t" + c[1] + "\t" + T(w.x) + "\t" + T(w.y) + "\t" + T(math.length(w))); } return s.ToString();
        }

        // removes free-standing trees within r metres of the segment
        string ClearTrees(float x0, float z0, float x1, float z1, float r)
        {
            int n = 0; var l = new Line2.Segment(new float2(x0, z0), new float2(x1, z1)); foreach (var e in qTree.ToEntityArray(Allocator.Temp)) if (MathUtils.Distance(l, EntityManager.GetComponentData<Game.Objects.Transform>(e).m_Position.xz, out _) < r) { EntityManager.AddComponent<Deleted>(e); n++; } return n + " trees removed";
        }

        // row: x z length name  -> the whole road (aggregate) gets the name that covers most of it
        string RoadNames(string[] rows)
        {
            var mitt = new List<KeyValuePair<Entity, float2>>(); var rost = new Dictionary<Entity, Dictionary<string, float>>();
            foreach (var e in qEdge.ToEntityArray(Allocator.Temp)) if (EntityManager.HasComponent<Aggregated>(e)) mitt.Add(new KeyValuePair<Entity, float2>(EntityManager.GetComponentData<Aggregated>(e).m_Aggregate, MathUtils.Position(EntityManager.GetComponentData<Curve>(e).m_Bezier, .5f).xz));
            foreach (var r in rows)
            {
                var c = r.Split('\t'); if (c.Length < 4) continue; var p = new float2(F(c[0]), F(c[1])); float b = 15f; Entity g = Entity.Null; foreach (var m in mitt) { float d = math.distance(m.Value, p); if (d < b) { b = d; g = m.Key; } }
                if (g == Entity.Null) continue; if (!rost.TryGetValue(g, out var v)) rost[g] = v = new Dictionary<string, float>(); v.TryGetValue(c[3], out var l); v[c[3]] = l + F(c[2]);
            }
            var s = new StringBuilder(); foreach (var g in rost) { string n = null; float b = 0; foreach (var v in g.Value) if (v.Value > b) { b = v.Value; n = v.Key; } NameQueueSystem.Queue_.Enqueue(new KeyValuePair<Entity, string>(g.Key, n)); s.AppendLine(n + " " + T(b) + " m"); }
            return s.ToString();
        }

        // row: filename x y z zoom pitch yaw [seconds]
        void Tour()
        {
            if (UnityEngine.Time.realtimeSinceStartup < tourNext) return;
            if (tourShot != null) { ScreenCapture.CaptureScreenshot(tourShot); tourShot = null; tourNext = UnityEngine.Time.realtimeSinceStartup + 0.4f; return; }
            if (tourQueue.Count == 0) return;
            var c = tourQueue.Dequeue().Split('\t'); SetCamera(new[] { "", c[1], c[2], c[3], c[4], c[5], c[6] }); tourShot = FilePath(c[0]); tourNext = UnityEngine.Time.realtimeSinceStartup + (c.Length > 7 ? F(c[7]) : 2f);
        }

        // content requirements (DLC etc.) of every tree and road prefab used in the loaded map
        string Prereqs()
        {
            var ant = new Dictionary<Entity, int>(); foreach (var q in new[] { qTree, qEdge }) foreach (var e in q.ToEntityArray(Allocator.Temp)) { var pf = EntityManager.GetComponentData<PrefabRef>(e).m_Prefab; ant.TryGetValue(pf, out var n); ant[pf] = n + 1; }
            var s = new StringBuilder(); foreach (var a in ant)
            {
                prefabs.TryGetPrefab<PrefabBase>(a.Key, out var p); string k = "no requirement"; if (EntityManager.HasComponent<ContentPrerequisiteData>(a.Key) && prefabs.TryGetPrefab<PrefabBase>(EntityManager.GetComponentData<ContentPrerequisiteData>(a.Key).m_ContentPrerequisite, out var kp)) k = "REQUIRES " + kp.name;
                s.AppendLine((p == null ? "?" : p.name) + "\t" + a.Value + "\t" + k + "\t" + (p != null && p.asset != null ? p.asset.path : "-"));
            }
            int alla = 0; foreach (var e in qTreePrefab.ToEntityArray(Allocator.Temp)) if (EntityManager.HasComponent<ContentPrerequisiteData>(e)) alla++; return s + "tree prefabs with requirements in the whole game: " + alla;
        }

        string TreeList()
        {
            treePrefabs = new Dictionary<string, Entity>(); var s = new StringBuilder();
            foreach (var e in qTreePrefab.ToEntityArray(Allocator.Temp)) { if (!prefabs.TryGetPrefab<PrefabBase>(e, out var p)) continue; treePrefabs[p.name] = e; var g = EntityManager.GetComponentData<ObjectGeometryData>(e); s.AppendLine(p.name + "\t" + T(g.m_Size) + "\t" + T(EntityManager.GetComponentData<TreeData>(e).m_WoodAmount)); }
            return s.ToString();
        }

        // row: prefab x z rotation(rad) age(0-1); 2000 per frame
        void PlantTrees()
        {
            if (treeQueue.Count == 0) return; if (treePrefabs == null) TreeList();
            EntityManager.CompleteAllTrackedJobs(); var hd = terrain.GetHeightData(true); var arch = EntityManager.CreateArchetype(ComponentType.ReadWrite<CreationDefinition>(), ComponentType.ReadWrite<ObjectDefinition>(), ComponentType.ReadWrite<Updated>(), ComponentType.ReadWrite<Deleted>());
            var rnd = new Unity.Mathematics.Random((uint)treeQueue.Count + 17);
            for (int i = 0; i < 2000 && treeQueue.Count > 0; i++)
            {
                var c = treeQueue.Dequeue().Split('\t'); if (!treePrefabs.TryGetValue(c[0], out var pf)) continue;
                var p = new float3(F(c[1]), 0, F(c[2])); p.y = TerrainUtils.SampleHeight(ref hd, p); var q = quaternion.RotateY(F(c[3]));
                var d = EntityManager.CreateEntity(arch);
                EntityManager.SetComponentData(d, new CreationDefinition { m_Prefab = pf, m_Flags = CreationFlags.Permanent, m_RandomSeed = rnd.NextInt() });
                EntityManager.SetComponentData(d, new ObjectDefinition { m_ParentMesh = -1, m_Position = p, m_LocalPosition = p, m_Rotation = q, m_LocalRotation = q, m_Scale = 1f, m_Intensity = 1f, m_Age = F(c[4]), m_Probability = 100, m_PrefabSubIndex = -1 });
            }
        }

        string Prefabs()
        {
            netPrefabs = new Dictionary<string, Entity>(); var s = new StringBuilder("name\ttype\twidth\televationLimit\tmaxSlope\tedgeMin\tedgeMax\tflags\tspeed\n"); var es = qNetPrefab.ToEntityArray(Allocator.Temp);
            foreach (var e in es)
            {
                if (!prefabs.TryGetPrefab<PrefabBase>(e, out var p)) continue; netPrefabs[p.name] = e; var g = EntityManager.GetComponentData<NetGeometryData>(e);
                float v = EntityManager.HasComponent<RoadData>(e) ? EntityManager.GetComponentData<RoadData>(e).m_SpeedLimit : EntityManager.HasComponent<TrackData>(e) ? EntityManager.GetComponentData<TrackData>(e).m_SpeedLimit : 0;
                s.Append(p.name + "\t" + p.GetType().Name + "\t" + T(g.m_DefaultWidth) + "\t" + T(g.m_ElevationLimit) + "\t" + T(g.m_MaxSlopeSteepness) + "\t" + T(g.m_EdgeLengthRange.min) + "\t" + T(g.m_EdgeLengthRange.max) + "\t" + g.m_Flags + "\t" + T(v) + "\n");
            }
            File.WriteAllText(FilePath("prefabs.tsv"), s.ToString(), Encoding.UTF8); return es.Length + " prefabs";
        }

        // row: prefab, bezier a b c d (x y z each), elevation at start, middle, end (0 = on the ground)
        string BuildNet(string[] rows)
        {
            if (netPrefabs == null) Prefabs();
            var nodes = new List<KeyValuePair<Entity, float3>>(); foreach (var e in qNode.ToEntityArray(Allocator.Temp)) nodes.Add(new KeyValuePair<Entity, float3>(e, EntityManager.GetComponentData<Node>(e).m_Position));
            int n = 0, snapped = 0; var rnd = new Unity.Mathematics.Random(4711);
            var pieces = new List<string[]>(); foreach (var r in rows) if (r.Trim().Length > 0) { var c = r.Split('\t'); if (!netPrefabs.ContainsKey(c[0])) return "ERROR unknown prefab " + c[0]; pieces.Add(c); }
            foreach (var c in pieces)
            {
                var k = new Bezier4x3(new float3(F(c[1]), F(c[2]), F(c[3])), new float3(F(c[4]), F(c[5]), F(c[6])), new float3(F(c[7]), F(c[8]), F(c[9])), new float3(F(c[10]), F(c[11]), F(c[12])));
                float e0 = F(c[13]), em = F(c[14]), e1 = F(c[15]);
                var d = EntityManager.CreateEntity();
                EntityManager.AddComponentData(d, new CreationDefinition { m_Prefab = netPrefabs[c[0]], m_Flags = CreationFlags.Permanent, m_RandomSeed = rnd.NextInt() });
                EntityManager.AddComponent<Updated>(d); EntityManager.AddComponent<Deleted>(d);
                var nc = new NetCourse { m_Curve = k, m_Elevation = em, m_Length = MathUtils.Length(k), m_FixedIndex = -1 };
                nc.m_StartPosition = Pos(k.a, MathUtils.StartTangent(k), 0f, e0, CoursePosFlags.IsFirst, nodes, ref snapped);
                nc.m_EndPosition = Pos(k.d, MathUtils.EndTangent(k), 1f, e1, CoursePosFlags.IsLast, nodes, ref snapped);
                EntityManager.AddComponentData(d, nc); defs.Add(d); n++;
            }
            return n + " pieces ordered, " + snapped + " ends snapped to existing nodes";
        }

        static CoursePos Pos(float3 p, float3 tan, float delta, float el, CoursePosFlags f, List<KeyValuePair<Entity, float3>> nodes, ref int snapped)
        {
            var cp = new CoursePos { m_Position = p, m_Rotation = NetUtils.GetNodeRotation(tan), m_CourseDelta = delta, m_Elevation = el, m_ParentMesh = -1, m_Flags = f | CoursePosFlags.DisableMerge };
            foreach (var n in nodes) if (math.distance(n.Value.xz, p.xz) < 0.5f && math.abs(n.Value.y - p.y) < 3f) { cp.m_Entity = n.Key; cp.m_Position = n.Value; snapped++; break; }
            return cp;
        }

        string DumpNet(string file)
        {
            var s = new StringBuilder(); int nn = 0, ne = 0;
            foreach (var e in qNode.ToEntityArray(Allocator.Temp))
            {
                var nd = EntityManager.GetComponentData<Node>(e); int k = EntityManager.HasBuffer<ConnectedEdge>(e) ? EntityManager.GetBuffer<ConnectedEdge>(e, true).Length : 0;
                float2 el = EntityManager.HasComponent<Game.Net.Elevation>(e) ? EntityManager.GetComponentData<Game.Net.Elevation>(e).m_Elevation : 0;
                s.Append("N\t" + e.Index + "\t" + PrefabName(EntityManager.GetComponentData<PrefabRef>(e).m_Prefab) + "\t" + T(nd.m_Position) + "\t" + T(el.x) + "\t" + k + "\t" + (EntityManager.HasComponent<Game.Net.OutsideConnection>(e) ? "OUT" : "") + "\n"); nn++;
            }
            foreach (var e in qEdge.ToEntityArray(Allocator.Temp))
            {
                var ed = EntityManager.GetComponentData<Edge>(e); var b = EntityManager.GetComponentData<Curve>(e).m_Bezier; float2 el = EntityManager.HasComponent<Game.Net.Elevation>(e) ? EntityManager.GetComponentData<Game.Net.Elevation>(e).m_Elevation : 0;
                string fl = ""; if (EntityManager.HasComponent<Composition>(e)) { var ce = EntityManager.GetComponentData<Composition>(e).m_Edge; if (EntityManager.HasComponent<NetCompositionData>(ce)) fl = EntityManager.GetComponentData<NetCompositionData>(ce).m_Flags.m_General.ToString(); }
                s.Append("E\t" + e.Index + "\t" + PrefabName(EntityManager.GetComponentData<PrefabRef>(e).m_Prefab) + "\t" + ed.m_Start.Index + "\t" + ed.m_End.Index + "\t" + T(b.a) + "\t" + T(b.b) + "\t" + T(b.c) + "\t" + T(b.d) + "\t" + T(el.x) + "\t" + fl + "\n"); ne++;
            }
            File.WriteAllText(FilePath(file), s.ToString(), Encoding.UTF8); return nn + " nodes, " + ne + " edges";
        }

        string ClearNet(string filter)
        {
            int n = 0; var es = qEdge.ToEntityArray(Allocator.Temp); var bort = new HashSet<Entity>(); var kvar = new HashSet<Entity>(); var ko = new HashSet<Entity>();
            foreach (var e in es) { var ed = EntityManager.GetComponentData<Edge>(e); if (PrefabName(EntityManager.GetComponentData<PrefabRef>(e).m_Prefab).Contains(filter)) { bort.Add(e); ko.Add(ed.m_Start); ko.Add(ed.m_End); } else { kvar.Add(ed.m_Start); kvar.Add(ed.m_End); } }
            foreach (var e in bort) { EntityManager.AddComponent<Deleted>(e); n++; }
            foreach (var e in ko) if (kvar.Contains(e)) EntityManager.AddComponent<Updated>(e); else EntityManager.AddComponent<Deleted>(e);
            return n + " edges removed";
        }

        string Icons()
        {
            var s = new StringBuilder(); foreach (var e in qIcon.ToEntityArray(Allocator.Temp)) { var i = EntityManager.GetComponentData<Icon>(e); s.AppendLine(PrefabName(EntityManager.GetComponentData<PrefabRef>(e).m_Prefab) + "\t" + i.m_Priority + "\t" + T(i.m_Location)); }
            return s.ToString();
        }

        string WaterDump()
        {
            var s = new StringBuilder(); foreach (var e in qWater.ToEntityArray(Allocator.Temp)) { var w = EntityManager.GetComponentData<Game.Simulation.WaterSourceData>(e); var t = EntityManager.GetComponentData<Game.Objects.Transform>(e); s.AppendLine(w.m_Id + "\t" + T(t.m_Position) + "\theight\t" + T(w.m_Height) + "\tradius\t" + T(w.m_Radius) + "\tconst\t" + w.m_ConstantDepth + "\tmult\t" + T(w.m_Multiplier) + "\tmod\t" + T(w.m_Modifier)); }
            return s.ToString();
        }

        string WaterAdd(float x, float z, float h, float r)
        {
            var hd = terrain.GetHeightData(true); var p = new float3(x, 0, z); p.y = TerrainUtils.SampleHeight(ref hd, p);
            var all = qWater.ToEntityArray(Allocator.Temp); Entity e;
            if (all.Length > 0) e = EntityManager.Instantiate(all[0]);
            else { e = EntityManager.CreateEntity(typeof(Game.Simulation.WaterSourceData), typeof(Game.Objects.Transform)); EntityManager.SetComponentData(e, new Game.Simulation.WaterSourceData { m_Modifier = 1f }); EntityManager.SetComponentData(e, new Game.Objects.Transform { m_Rotation = quaternion.identity }); }
            var w = EntityManager.GetComponentData<Game.Simulation.WaterSourceData>(e); w.m_Height = h; w.m_Radius = r; w.m_Polluted = 0; w.m_Id = water.GetNextSourceId(); EntityManager.SetComponentData(e, w);
            var t = EntityManager.GetComponentData<Game.Objects.Transform>(e); t.m_Position = p; EntityManager.SetComponentData(e, t);
            EntityManager.AddComponent<Created>(e); EntityManager.AddComponent<Updated>(e); return "new " + w.m_Id + " " + T(p);
        }

        string WaterSet(float x, float z, float h, float r)
        {
            foreach (var e in qWater.ToEntityArray(Allocator.Temp)) { var t = EntityManager.GetComponentData<Game.Objects.Transform>(e); if (math.distance(t.m_Position.xz, new float2(x, z)) > 60) continue;
                var w = EntityManager.GetComponentData<Game.Simulation.WaterSourceData>(e); var hd = terrain.GetHeightData(true); w.m_Height = h; w.m_Radius = r; t.m_Position = new float3(x, 0, z); t.m_Position.y = TerrainUtils.SampleHeight(ref hd, t.m_Position);
                EntityManager.SetComponentData(e, w); EntityManager.SetComponentData(e, t); EntityManager.AddComponent<Updated>(e); return "set " + w.m_Id + " " + T(t.m_Position); }
            return "ERROR no source there";
        }

        string WaterDel(float x, float z, float d)
        {
            int n = 0; foreach (var e in qWater.ToEntityArray(Allocator.Temp)) if (math.distance(EntityManager.GetComponentData<Game.Objects.Transform>(e).m_Position.xz, new float2(x, z)) < d) { EntityManager.AddComponent<Deleted>(e); n++; }
            return n + " removed";
        }

        // points file: x z per row -> x z ground waterdepth
        string Measure(string fin, string fut)
        {
            var hd = terrain.GetHeightData(true); var ws = water.GetSurfaceData(out var dep); dep.Complete(); var s = new StringBuilder(); int n = 0;
            foreach (var r in File.ReadAllLines(FilePath(fin))) { var c = r.Split('\t'); if (c.Length < 2) continue; var p = new float3(F(c[0]), 0, F(c[1])); float y = TerrainUtils.SampleHeight(ref hd, p); s.Append(c[0] + "\t" + c[1] + "\t" + T(y) + "\t" + T(WaterUtils.SampleDepth(ref ws, p)) + "\n"); n++; }
            File.WriteAllText(FilePath(fut), s.ToString()); return n + " points";
        }

        // points file: x z per row -> x z ground waterdepth vx vz (water velocity)
        string Flow(string fin, string fut)
        {
            var hd = terrain.GetHeightData(true); var ws = water.GetSurfaceData(out var dep); dep.Complete(); var vs = water.GetVelocitiesSurfaceData(out var dep2); dep2.Complete(); var s = new StringBuilder(); int n = 0;
            foreach (var r in File.ReadAllLines(FilePath(fin))) { var c = r.Split((char)9); if (c.Length < 2) continue; var p = new float3(F(c[0]), 0, F(c[1])); float y = TerrainUtils.SampleHeight(ref hd, p); var v = WaterUtils.SampleVelocity(ref vs, p); s.Append(c[0] + "\t" + c[1] + "\t" + T(y) + "\t" + T(WaterUtils.SampleDepth(ref ws, p)) + "\t" + v.x.ToString("R", CultureInfo.InvariantCulture) + "\t" + v.y.ToString("R", CultureInfo.InvariantCulture) + "\n"); n++; }
            File.WriteAllText(FilePath(fut), s.ToString()); return n + " points";
        }

        static List<Game.Assets.MapMetadata> AllMaps() { var l = new List<Game.Assets.MapMetadata>(); foreach (var m in Colossal.IO.AssetDatabase.AssetDatabase.global.GetAssets(default(Colossal.IO.AssetDatabase.SearchFilter<Game.Assets.MapMetadata>))) l.Add(m); return l; }
        string Maps() { var s = new StringBuilder(); foreach (var m in AllMaps()) s.AppendLine(m.name + "\t" + m.id); return s.ToString(); }
        string LoadMap(string n)
        {
            foreach (var m in AllMaps()) if (m.name == n) { _ = World.GetOrCreateSystemManaged<Game.UI.Editor.MapPanelSystem>().LoadMap(m.id); return "loading " + n; }
            return "ERROR no such map " + n;
        }
        // Never overwrites a real map: an existing map may only be replaced if its name ends in _work or _test
        string SaveMap(string n)
        {
            if (n.Length == 0 || n.IndexOfAny(Path.GetInvalidFileNameChars()) >= 0) return "ERROR bad name " + n;
            if (!n.EndsWith("_work") && !n.EndsWith("_test")) foreach (var m0 in AllMaps()) if (string.Equals(m0.name, n, StringComparison.OrdinalIgnoreCase)) return "ERROR " + n + " exists; only *_work and *_test may be overwritten";
            var db = Colossal.IO.AssetDatabase.AssetDatabase.user; var mp = World.GetOrCreateSystemManaged<Game.UI.Editor.MapPanelSystem>();
            _ = mp.SaveMap(n, Colossal.Hash128.Empty, null, db, Game.SceneFlow.SaveHelpers.GetAssetDataPath<Game.Assets.MapMetadata>(db, n), true, m => File.WriteAllText(FilePath("saved.txt"), n + " " + DateTime.Now.ToString("s")));
            return "saving " + n;
        }
        string ImportHeight(string path, bool world_)
        {
            var img = Colossal.IO.AssetDatabase.ImageAsset.ImportImageFromPath(path); if (img == null) return "ERROR cannot read " + path;
            using (img)
            {
                var t = img.Load(srgb: true); if (!TerrainSystem.IsValidHeightmapFormat(t)) return "ERROR format " + t.width + " " + t.graphicsFormat;
                if (world_) terrain.ReplaceWorldHeightmap(t); else terrain.ReplaceHeightmap(t); return "ok " + t.width + "x" + t.height + " " + t.graphicsFormat;
            }
        }

        // A test game must never autosave: autosaving prunes the user's older autosaves. Changes memory only, not the setting.
        string AutosaveOff()
        {
            var f = typeof(Game.AutoSaveSystem).GetField("m_LastAutoSaveCheck", System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.NonPublic); if (f == null) return "ERROR field missing";
            var sy = World.GetOrCreateSystemManaged<Game.AutoSaveSystem>(); f.SetValue(sy, -1f); return "autosave " + f.GetValue(sy);
        }
        string NewGame(string n)
        {
            foreach (var m in AllMaps()) if (m.name == n)
            {
                var ms = World.GetOrCreateSystemManaged<Game.UI.MapMetadataSystem>(); ms.mapName = m.target.displayName; ms.prefabReferences = m.target.prefabReferences;
                testGame = true; _ = Game.SceneFlow.GameManager.instance.Load(GameMode.Game, Colossal.Serialization.Entities.Purpose.NewGame, m); return "new game " + n;
            }
            return "ERROR no such map " + n;
        }
        // appends one row per train car: frame, car, train, x y z, speed, prefab
        string Trains(string file)
        {
            var q = GetEntityQuery(ComponentType.ReadOnly<Game.Vehicles.Train>(), ComponentType.ReadOnly<Game.Objects.Transform>(), ComponentType.ReadOnly<PrefabRef>(), ComponentType.Exclude<Deleted>(), ComponentType.Exclude<Temp>());
            var s = new StringBuilder(); var es = q.ToEntityArray(Allocator.Temp); var tag = new HashSet<Entity>();
            foreach (var e in es)
            {
                var c = EntityManager.HasComponent<Game.Vehicles.Controller>(e) ? EntityManager.GetComponentData<Game.Vehicles.Controller>(e).m_Controller : e; tag.Add(c); float v = EntityManager.HasComponent<Game.Vehicles.TrainNavigation>(e) ? EntityManager.GetComponentData<Game.Vehicles.TrainNavigation>(e).m_Speed : -1;
                s.Append(sim.frameIndex + "\t" + e.Index + "\t" + c.Index + "\t" + T(EntityManager.GetComponentData<Game.Objects.Transform>(e).m_Position) + "\t" + T(v) + "\t" + PrefabName(EntityManager.GetComponentData<PrefabRef>(e).m_Prefab) + "\n");
            }
            File.AppendAllText(FilePath(file), s.ToString()); return "frame " + sim.frameIndex + " trains " + tag.Count + " cars " + es.Length;
        }

        // camera x y z zoom pitch yaw
        string SetCamera(string[] a)
        {
            var k = cam.activeCameraController; if (k == null) return "no camera"; if (a.Length < 5) return "pivot " + k.pivot + " zoom " + T(k.zoom) + " rot " + k.rotation;
            k.pivot = new Vector3(F(a[1]), F(a[2]), F(a[3])); k.rotation = new Vector3(F(a[5]), F(a[6]), 0); k.zoom = F(a[4]); return "ok";
        }

        string Components(float x, float z)
        {
            Entity b = Entity.Null; float d = 1e9f; foreach (var e in qEdge.ToEntityArray(Allocator.Temp)) { var c = EntityManager.GetComponentData<Curve>(e).m_Bezier; float q = math.distance(MathUtils.Position(c, .5f).xz, new float2(x, z)); if (q < d) { d = q; b = e; } }
            if (b == Entity.Null) return "none"; var s = new StringBuilder(); var ed = EntityManager.GetComponentData<Edge>(b);
            foreach (var e in new[] { b, ed.m_Start, ed.m_End }) { s.Append(e.Index + ": "); foreach (var t in EntityManager.GetComponentTypes(e, Allocator.Temp)) s.Append(t.GetManagedType()?.Name + " "); s.AppendLine(); }
            return s.ToString();
        }
    }
}
