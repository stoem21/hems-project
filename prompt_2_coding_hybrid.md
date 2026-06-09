# Prompt 2 — Coding prompt: full hybrid dashboard (Vite + React + recharts + FastAPI + Cloudflare Tunnel)

Paste this entire prompt into a Claude Code session to build the complete project from scratch.

---

```
Build a full hybrid HEMS (Home Energy Management System) research dashboard. Two parts: a Vite + React frontend served by FastAPI, and a FastAPI backend for simulation. Everything runs locally on a Mac Mini and is exposed via a single Cloudflare Tunnel on one port.

## Stack

- Frontend: Vite + React (functional components + hooks), recharts for all charts, no CSS framework — plain CSS with variables
- Backend: FastAPI (Python), serves the built React app as static files and exposes simulation API endpoints
- One port: 8000. FastAPI serves both the frontend (GET /) and the API (POST /simulate etc.)
- Tunnel: Cloudflare Tunnel pointing to localhost:8000

---

## Part A — Vite + React frontend

### Scaffold

```bash
npm create vite@latest hems-frontend -- --template react
cd hems-frontend
npm install recharts
npm install react-router-dom
```

### Config — vite.config.js

Add a dev proxy so API calls work during local development without the tunnel:

```js
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/simulate':        'http://localhost:8000',
      '/health':          'http://localhost:8000',
      '/explain':         'http://localhost:8000',
      '/household-range': 'http://localhost:8000',
    }
  },
  build: {
    outDir: '../hems-backend/dist'
  }
})
```

The build output goes directly into hems-backend/dist so FastAPI can serve it immediately after build.

### Folder structure

```
hems-frontend/
├── src/
│   ├── main.jsx
│   ├── App.jsx               ← tab navigation + layout
│   ├── config.js             ← BACKEND_URL (empty string = same origin)
│   ├── data/
│   │   └── dashboardData.js  ← all pre-aggregated data as JS exports
│   ├── components/
│   │   ├── Overview.jsx
│   │   ├── HouseholdDrilldown.jsx
│   │   ├── ClusterAnalysis.jsx
│   │   ├── RobustnessHeatmap.jsx
│   │   └── DigitalTwin.jsx
│   └── hooks/
│       └── useBackendHealth.js
├── vite.config.js
└── package.json
```

---

### Data — src/data/dashboardData.js

Paste this pre-aggregated data exactly. Do NOT read CSV files at runtime — all data is baked in here.

```js
export const ALGO_MEANS = {"no_battery":2003.37,"rule_based":1580.88,"R-DDPG":1352.23,"R-SAC":1368.93,"R-TD3":1388.98,"V-DDPG":1284.55,"V-SAC":1305.59,"V-TD3":1296.03,"N-DDPG":1276.56,"N-SAC":1302.23,"N-TD3":1283.45,"I-DDPG":1281.5,"I-SAC":1301.89,"I-TD3":1263.82}

export const SAVING_PCT = {"no_battery":0.0,"rule_based":21.09,"R-DDPG":32.5,"R-SAC":31.67,"R-TD3":30.67,"V-DDPG":35.88,"V-SAC":34.83,"V-TD3":35.31,"N-DDPG":36.28,"N-SAC":35.0,"N-TD3":35.94,"I-DDPG":36.03,"I-SAC":35.01,"I-TD3":36.92}

export const HH_DATA = {"1":{"cluster":0,"costs":{"no_battery":2261.28,"rule_based":1935.95,"R-DDPG":1389.39,"R-SAC":1376.72,"R-TD3":1458.79,"V-DDPG":1249.37,"V-SAC":1295.9,"V-TD3":1331.36,"N-DDPG":1252.31,"N-SAC":1253.2,"N-TD3":1309.29,"I-DDPG":1282.79,"I-SAC":1354.97,"I-TD3":1242.83}},"3":{"cluster":0,"costs":{"no_battery":665.17,"rule_based":505.66,"R-DDPG":298.91,"R-SAC":328.55,"R-TD3":307.76,"V-DDPG":294.0,"V-SAC":314.88,"V-TD3":280.43,"N-DDPG":294.81,"N-SAC":307.42,"N-TD3":285.24,"I-DDPG":320.16,"I-SAC":322.81,"I-TD3":297.78}},"5":{"cluster":1,"costs":{"no_battery":1797.76,"rule_based":1438.4,"R-DDPG":1315.49,"R-SAC":1325.2,"R-TD3":1341.48,"V-DDPG":1207.86,"V-SAC":1220.73,"V-TD3":1221.46,"N-DDPG":1205.75,"N-SAC":1220.92,"N-TD3":1211.18,"I-DDPG":1203.86,"I-SAC":1216.39,"I-TD3":1199.01}},"9":{"cluster":0,"costs":{"no_battery":1480.47,"rule_based":1154.57,"R-DDPG":959.92,"R-SAC":983.97,"R-TD3":990.93,"V-DDPG":881.0,"V-SAC":906.51,"V-TD3":887.73,"N-DDPG":880.94,"N-SAC":906.47,"N-TD3":883.53,"I-DDPG":886.67,"I-SAC":907.57,"I-TD3":876.18}},"12":{"cluster":2,"costs":{"no_battery":1827.91,"rule_based":1445.27,"R-DDPG":1294.06,"R-SAC":1316.88,"R-TD3":1325.37,"V-DDPG":1227.26,"V-SAC":1212.29,"V-TD3":1226.9,"N-DDPG":1198.63,"N-SAC":1221.3,"N-TD3":1205.41,"I-DDPG":1198.85,"I-SAC":1194.83,"I-TD3":1182.35}},"14":{"cluster":1,"costs":{"no_battery":1503.78,"rule_based":1166.79,"R-DDPG":883.44,"R-SAC":914.72,"R-TD3":911.35,"V-DDPG":839.68,"V-SAC":861.21,"V-TD3":846.48,"N-DDPG":834.63,"N-SAC":865.15,"N-TD3":839.37,"I-DDPG":844.37,"I-SAC":865.78,"I-TD3":831.36}},"16":{"cluster":1,"costs":{"no_battery":2256.82,"rule_based":1550.69,"R-DDPG":1402.49,"R-SAC":1419.64,"R-TD3":1455.13,"V-DDPG":1244.83,"V-SAC":1267.35,"V-TD3":1259.14,"N-DDPG":1231.96,"N-SAC":1252.56,"N-TD3":1247.36,"I-DDPG":1247.78,"I-SAC":1251.82,"I-TD3":1223.56}},"17":{"cluster":2,"costs":{"no_battery":2933.91,"rule_based":2363.16,"R-DDPG":2264.22,"R-SAC":2280.7,"R-TD3":2318.44,"V-DDPG":2187.01,"V-SAC":2176.76,"V-TD3":2193.96,"N-DDPG":2160.45,"N-SAC":2187.41,"N-TD3":2171.16,"I-DDPG":2166.63,"I-SAC":2152.57,"I-TD3":2137.54}},"18":{"cluster":3,"costs":{"no_battery":2757.71,"rule_based":2188.77,"R-DDPG":2003.02,"R-SAC":2025.65,"R-TD3":2045.87,"V-DDPG":1883.98,"V-SAC":1912.26,"V-TD3":1889.97,"N-DDPG":1868.67,"N-SAC":1927.04,"N-TD3":1884.13,"I-DDPG":1885.42,"I-SAC":1924.45,"I-TD3":1860.96}},"25":{"cluster":3,"costs":{"no_battery":2359.78,"rule_based":1801.11,"R-DDPG":1695.38,"R-SAC":1731.83,"R-TD3":1739.97,"V-DDPG":1630.69,"V-SAC":1624.79,"V-TD3":1625.26,"N-DDPG":1605.66,"N-SAC":1632.91,"N-TD3":1606.21,"I-DDPG":1616.94,"I-SAC":1625.55,"I-TD3":1588.61}},"26":{"cluster":1,"costs":{"no_battery":2715.15,"rule_based":2394.97,"R-DDPG":2232.42,"R-SAC":2235.17,"R-TD3":2258.61,"V-DDPG":2169.34,"V-SAC":2185.9,"V-TD3":2187.01,"N-DDPG":2156.13,"N-SAC":2175.52,"N-TD3":2173.96,"I-DDPG":2157.16,"I-SAC":2167.78,"I-TD3":2150.61}},"33":{"cluster":3,"costs":{"no_battery":2546.87,"rule_based":1849.04,"R-DDPG":1662.13,"R-SAC":1693.14,"R-TD3":1714.78,"V-DDPG":1555.33,"V-SAC":1550.42,"V-TD3":1542.58,"N-DDPG":1527.78,"N-SAC":1562.61,"N-TD3":1529.6,"I-DDPG":1560.67,"I-SAC":1566.91,"I-TD3":1518.74}},"36":{"cluster":0,"costs":{"no_battery":2016.88,"rule_based":1761.07,"R-DDPG":1511.4,"R-SAC":1518.54,"R-TD3":1538.23,"V-DDPG":1434.79,"V-SAC":1488.66,"V-TD3":1482.55,"N-DDPG":1448.86,"N-SAC":1474.41,"N-TD3":1463.38,"I-DDPG":1402.33,"I-SAC":1463.62,"I-TD3":1424.11}},"37":{"cluster":2,"costs":{"no_battery":1151.25,"rule_based":834.22,"R-DDPG":552.68,"R-SAC":579.6,"R-TD3":572.91,"V-DDPG":562.18,"V-SAC":578.71,"V-TD3":552.24,"N-DDPG":557.9,"N-SAC":574.26,"N-TD3":552.5,"I-DDPG":577.09,"I-SAC":581.85,"I-TD3":564.18}},"45":{"cluster":3,"costs":{"no_battery":995.65,"rule_based":757.67,"R-DDPG":427.74,"R-SAC":448.26,"R-TD3":441.13,"V-DDPG":406.19,"V-SAC":426.3,"V-TD3":400.05,"N-DDPG":413.14,"N-SAC":417.16,"N-TD3":401.27,"I-DDPG":424.04,"I-SAC":433.46,"I-TD3":410.92}},"48":{"cluster":1,"costs":{"no_battery":1115.58,"rule_based":775.28,"R-DDPG":480.47,"R-SAC":503.36,"R-TD3":513.8,"V-DDPG":433.03,"V-SAC":453.1,"V-TD3":432.9,"N-DDPG":429.47,"N-SAC":442.76,"N-TD3":427.44,"I-DDPG":454.54,"I-SAC":458.9,"I-TD3":427.57}},"52":{"cluster":0,"costs":{"no_battery":1742.1,"rule_based":1376.93,"R-DDPG":1124.43,"R-SAC":1146.21,"R-TD3":1154.07,"V-DDPG":1040.38,"V-SAC":1073.48,"V-TD3":1049.33,"N-DDPG":1042.73,"N-SAC":1080.17,"N-TD3":1045.7,"I-DDPG":1043.47,"I-SAC":1075.1,"I-TD3":1032.57}},"55":{"cluster":3,"costs":{"no_battery":2784.5,"rule_based":2087.8,"R-DDPG":1946.18,"R-SAC":1956.14,"R-TD3":1987.32,"V-DDPG":1806.89,"V-SAC":1831.02,"V-TD3":1809.8,"N-DDPG":1796.96,"N-SAC":1830.8,"N-TD3":1799.96,"I-DDPG":1804.67,"I-SAC":1820.97,"I-TD3":1783.92}},"56":{"cluster":0,"costs":{"no_battery":3492.15,"rule_based":3136.24,"R-DDPG":2864.3,"R-SAC":2869.68,"R-TD3":2904.5,"V-DDPG":2848.3,"V-SAC":2880.51,"V-TD3":2878.39,"N-DDPG":2836.73,"N-SAC":2857.55,"N-TD3":2853.18,"I-DDPG":2776.48,"I-SAC":2843.58,"I-TD3":2796.37}},"57":{"cluster":3,"costs":{"no_battery":1881.82,"rule_based":1457.48,"R-DDPG":1175.56,"R-SAC":1203.79,"R-TD3":1208.11,"V-DDPG":1145.78,"V-SAC":1185.39,"V-TD3":1156.28,"N-DDPG":1131.49,"N-SAC":1182.69,"N-TD3":1140.29,"I-DDPG":1137.78,"I-SAC":1177.42,"I-TD3":1126.08}},"59":{"cluster":1,"costs":{"no_battery":2379.47,"rule_based":1828.42,"R-DDPG":1467.22,"R-SAC":1455.54,"R-TD3":1526.63,"V-DDPG":1355.62,"V-SAC":1353.69,"V-TD3":1386.95,"N-DDPG":1348.99,"N-SAC":1353.0,"N-TD3":1369.53,"I-DDPG":1362.3,"I-SAC":1373.95,"I-TD3":1318.43}},"63":{"cluster":2,"costs":{"no_battery":2135.68,"rule_based":1725.7,"R-DDPG":1619.8,"R-SAC":1640.89,"R-TD3":1664.22,"V-DDPG":1526.27,"V-SAC":1522.07,"V-TD3":1534.58,"N-DDPG":1510.35,"N-SAC":1529.72,"N-TD3":1523.67,"I-DDPG":1511.1,"I-SAC":1498.72,"I-TD3":1497.85}},"64":{"cluster":0,"costs":{"no_battery":2106.09,"rule_based":1710.52,"R-DDPG":1471.61,"R-SAC":1481.78,"R-TD3":1500.11,"V-DDPG":1387.76,"V-SAC":1450.68,"V-TD3":1429.48,"N-DDPG":1400.82,"N-SAC":1431.31,"N-TD3":1409.99,"I-DDPG":1365.61,"I-SAC":1425.58,"I-TD3":1375.44}},"73":{"cluster":1,"costs":{"no_battery":1529.22,"rule_based":1111.07,"R-DDPG":755.25,"R-SAC":777.53,"R-TD3":803.91,"V-DDPG":690.6,"V-SAC":713.58,"V-TD3":696.16,"N-DDPG":687.52,"N-SAC":704.74,"N-TD3":692.13,"I-DDPG":708.01,"I-SAC":723.5,"I-TD3":673.23}},"76":{"cluster":1,"costs":{"no_battery":1593.55,"rule_based":1317.64,"R-DDPG":998.84,"R-SAC":1026.25,"R-TD3":1030.18,"V-DDPG":967.62,"V-SAC":976.62,"V-TD3":969.56,"N-DDPG":953.54,"N-SAC":985.44,"N-TD3":958.21,"I-DDPG":960.56,"I-SAC":983.56,"I-TD3":951.44}},"78":{"cluster":2,"costs":{"no_battery":1548.39,"rule_based":1166.56,"R-DDPG":805.46,"R-SAC":826.41,"R-TD3":858.82,"V-DDPG":773.12,"V-SAC":787.22,"V-TD3":782.08,"N-DDPG":756.32,"N-SAC":784.09,"N-TD3":763.41,"I-DDPG":760.33,"I-SAC":783.47,"I-TD3":726.74}},"88":{"cluster":2,"costs":{"no_battery":746.18,"rule_based":550.67,"R-DDPG":252.31,"R-SAC":266.04,"R-TD3":265.24,"V-DDPG":247.61,"V-SAC":266.0,"V-TD3":238.83,"N-DDPG":247.95,"N-SAC":253.18,"N-TD3":243.15,"I-DDPG":276.77,"I-SAC":279.18,"I-TD3":249.06}},"91":{"cluster":2,"costs":{"no_battery":3126.29,"rule_based":2541.68,"R-DDPG":2515.88,"R-SAC":2543.76,"R-TD3":2555.61,"V-DDPG":2523.35,"V-SAC":2610.87,"V-TD3":2547.49,"N-DDPG":2505.44,"N-SAC":2624.07,"N-TD3":2503.54,"I-DDPG":2481.01,"I-SAC":2516.35,"I-TD3":2469.55}},"92":{"cluster":2,"costs":{"no_battery":1746.21,"rule_based":1395.52,"R-DDPG":1261.59,"R-SAC":1270.08,"R-TD3":1277.75,"V-DDPG":1240.28,"V-SAC":1238.7,"V-TD3":1242.65,"N-DDPG":1226.74,"N-SAC":1237.55,"N-TD3":1228.23,"I-DDPG":1224.83,"I-SAC":1224.13,"I-TD3":1219.05}},"95":{"cluster":0,"costs":{"no_battery":3477.7,"rule_based":2785.37,"R-DDPG":2484.82,"R-SAC":2468.45,"R-TD3":2559.31,"V-DDPG":2300.85,"V-SAC":2312.17,"V-TD3":2347.81,"N-DDPG":2301.6,"N-SAC":2275.3,"N-TD3":2324.2,"I-DDPG":2304.65,"I-SAC":2342.07,"I-TD3":2248.4}},"97":{"cluster":3,"costs":{"no_battery":1364.14,"rule_based":910.35,"R-DDPG":731.68,"R-SAC":751.35,"R-TD3":754.97,"V-DDPG":718.0,"V-SAC":767.68,"V-TD3":713.48,"N-DDPG":727.94,"N-SAC":781.51,"N-TD3":707.9,"I-DDPG":745.2,"I-SAC":776.32,"I-TD3":737.33}},"100":{"cluster":3,"costs":{"no_battery":2068.29,"rule_based":1563.6,"R-DDPG":1423.24,"R-SAC":1439.91,"R-TD3":1462.07,"V-DDPG":1326.49,"V-SAC":1333.43,"V-TD3":1330.0,"N-DDPG":1307.54,"N-SAC":1339.24,"N-TD3":1316.35,"I-DDPG":1315.77,"I-SAC":1327.33,"I-TD3":1300.46}}}

export const CLUSTER_DATA = {"0":{"no_battery":2155.23,"rule_based":1795.79,"R-DDPG":1513.1,"R-SAC":1521.74,"R-TD3":1551.71,"V-DDPG":1429.55,"V-SAC":1465.35,"V-TD3":1460.89,"N-DDPG":1432.35,"N-SAC":1448.23,"N-TD3":1446.81,"I-DDPG":1422.77,"I-SAC":1466.91,"I-TD3":1411.71},"1":{"no_battery":1861.42,"rule_based":1447.91,"R-DDPG":1191.95,"R-SAC":1207.18,"R-TD3":1230.14,"V-DDPG":1113.57,"V-SAC":1129.02,"V-TD3":1124.96,"N-DDPG":1106.0,"N-SAC":1125.01,"N-TD3":1114.9,"I-DDPG":1117.32,"I-SAC":1130.21,"I-TD3":1096.9},"2":{"no_battery":1901.98,"rule_based":1502.85,"R-DDPG":1320.75,"R-SAC":1340.55,"R-TD3":1354.79,"V-DDPG":1285.89,"V-SAC":1299.08,"V-TD3":1289.84,"N-DDPG":1270.47,"N-SAC":1301.45,"N-TD3":1273.88,"I-DDPG":1274.58,"I-SAC":1278.89,"I-TD3":1255.79},"3":{"no_battery":2094.85,"rule_based":1576.98,"R-DDPG":1383.12,"R-SAC":1406.26,"R-TD3":1419.28,"V-DDPG":1309.17,"V-SAC":1328.91,"V-TD3":1308.43,"N-DDPG":1297.4,"N-SAC":1334.24,"N-TD3":1298.21,"I-DDPG":1311.31,"I-SAC":1331.55,"I-TD3":1290.88}}

export const ROBUSTNESS = {"V-DDPG":{"noise":{"5.0":1284.63,"10.0":1284.81,"15.0":1285.09,"20.0":1285.44},"drift_p":{"5.0":1282.11,"10.0":1279.91,"15.0":1277.9,"20.0":1276.07},"drift_n":{"5.0":1287.24,"10.0":1290.19,"15.0":1293.41,"20.0":1296.92},"bias_p":{"5.0":1279.05,"10.0":1274.55,"15.0":1270.98,"20.0":1268.21},"bias_n":{"5.0":1291.21,"10.0":1299.21,"15.0":1308.84,"20.0":1320.51}},"V-SAC":{"noise":{"5.0":1305.69,"10.0":1306.06,"15.0":1306.67,"20.0":1307.51},"drift_p":{"5.0":1302.53,"10.0":1299.72,"15.0":1297.14,"20.0":1294.79},"drift_n":{"5.0":1308.9,"10.0":1312.45,"15.0":1316.3,"20.0":1320.48},"bias_p":{"5.0":1297.82,"10.0":1291.36,"15.0":1286.05,"20.0":1281.74},"bias_n":{"5.0":1314.81,"10.0":1325.72,"15.0":1338.69,"20.0":1354.0}},"V-TD3":{"noise":{"5.0":1296.08,"10.0":1296.21,"15.0":1296.42,"20.0":1296.74},"drift_p":{"5.0":1292.63,"10.0":1289.47,"15.0":1286.5,"20.0":1283.73},"drift_n":{"5.0":1299.65,"10.0":1303.49,"15.0":1307.59,"20.0":1311.93},"bias_p":{"5.0":1288.16,"10.0":1281.46,"15.0":1275.83,"20.0":1271.18},"bias_n":{"5.0":1305.17,"10.0":1315.76,"15.0":1328.12,"20.0":1342.7}},"N-DDPG":{"noise":{"5.0":1276.6,"10.0":1276.73,"15.0":1276.95,"20.0":1277.25},"drift_p":{"5.0":1274.33,"10.0":1272.36,"15.0":1270.6,"20.0":1269.07},"drift_n":{"5.0":1279.04,"10.0":1281.8,"15.0":1284.84,"20.0":1288.21},"bias_p":{"5.0":1271.45,"10.0":1267.41,"15.0":1264.36,"20.0":1262.1},"bias_n":{"5.0":1282.86,"10.0":1290.53,"15.0":1299.75,"20.0":1310.83}},"N-SAC":{"noise":{"5.0":1302.3,"10.0":1302.57,"15.0":1303.04,"20.0":1303.7},"drift_p":{"5.0":1299.32,"10.0":1296.64,"15.0":1294.17,"20.0":1291.88},"drift_n":{"5.0":1305.39,"10.0":1308.84,"15.0":1312.57,"20.0":1316.63},"bias_p":{"5.0":1294.93,"10.0":1288.71,"15.0":1283.45,"20.0":1279.04},"bias_n":{"5.0":1310.77,"10.0":1320.77,"15.0":1332.55,"20.0":1346.41}},"N-TD3":{"noise":{"5.0":1283.53,"10.0":1283.68,"15.0":1283.93,"20.0":1284.24},"drift_p":{"5.0":1280.47,"10.0":1277.7,"15.0":1275.14,"20.0":1272.79},"drift_n":{"5.0":1286.67,"10.0":1290.13,"15.0":1293.83,"20.0":1297.78},"bias_p":{"5.0":1276.74,"10.0":1271.16,"15.0":1266.65,"20.0":1263.08},"bias_n":{"5.0":1291.42,"10.0":1300.72,"15.0":1311.64,"20.0":1324.65}},"I-DDPG":{"noise":{"5.0":1281.5,"10.0":1281.59,"15.0":1281.77,"20.0":1282.06},"drift_p":{"5.0":1280.17,"10.0":1279.03,"15.0":1278.09,"20.0":1277.34},"drift_n":{"5.0":1283.0,"10.0":1284.74,"15.0":1286.74,"20.0":1289.04},"bias_p":{"5.0":1278.2,"10.0":1275.72,"15.0":1273.83,"20.0":1272.45},"bias_n":{"5.0":1285.6,"10.0":1290.85,"15.0":1297.49,"20.0":1305.86}},"I-SAC":{"noise":{"5.0":1301.97,"10.0":1302.19,"15.0":1302.58,"20.0":1303.14},"drift_p":{"5.0":1300.49,"10.0":1299.19,"15.0":1297.99,"20.0":1296.88},"drift_n":{"5.0":1303.41,"10.0":1305.04,"15.0":1306.81,"20.0":1308.73},"bias_p":{"5.0":1297.56,"10.0":1293.92,"15.0":1290.9,"20.0":1288.45},"bias_n":{"5.0":1307.04,"10.0":1313.09,"15.0":1320.26,"20.0":1328.79}},"I-TD3":{"noise":{"5.0":1263.87,"10.0":1264.02,"15.0":1264.27,"20.0":1264.61},"drift_p":{"5.0":1262.48,"10.0":1261.35,"15.0":1260.39,"20.0":1259.62},"drift_n":{"5.0":1265.39,"10.0":1267.22,"15.0":1269.32,"20.0":1271.7},"bias_p":{"5.0":1260.44,"10.0":1257.87,"15.0":1256.02,"20.0":1254.75},"bias_n":{"5.0":1268.2,"10.0":1273.73,"15.0":1280.64,"20.0":1289.08}}}

export const NO_ERR_MEANS = {"V-DDPG":1284.55,"V-SAC":1305.59,"V-TD3":1296.03,"N-DDPG":1276.56,"N-SAC":1302.23,"N-TD3":1283.45,"I-DDPG":1281.5,"I-SAC":1301.89,"I-TD3":1263.82}

export const STRATEGY_COLORS = {
  'no_battery': '#D85A30',
  'rule_based': '#D85A30',
  'R-DDPG': '#888780', 'R-SAC': '#888780', 'R-TD3': '#888780',
  'V-DDPG': '#378ADD', 'V-SAC': '#378ADD', 'V-TD3': '#378ADD',
  'N-DDPG': '#1D9E75', 'N-SAC': '#1D9E75', 'N-TD3': '#1D9E75',
  'I-DDPG': '#639922', 'I-SAC': '#639922', 'I-TD3': '#639922',
}

export const STRATEGY_LABELS = {
  'no_battery': 'No battery', 'rule_based': 'Rule-based',
  'R-DDPG': 'Reactive', 'R-SAC': 'Reactive', 'R-TD3': 'Reactive',
  'V-DDPG': 'Vanilla', 'V-SAC': 'Vanilla', 'V-TD3': 'Vanilla',
  'N-DDPG': 'Noise', 'N-SAC': 'Noise', 'N-TD3': 'Noise',
  'I-DDPG': 'Interval', 'I-SAC': 'Interval', 'I-TD3': 'Interval',
}

export const ALL_ALGOS = ['no_battery','rule_based','R-DDPG','R-SAC','R-TD3','V-DDPG','V-SAC','V-TD3','N-DDPG','N-SAC','N-TD3','I-DDPG','I-SAC','I-TD3']
export const ERR_ALGOS = ['V-DDPG','V-SAC','V-TD3','N-DDPG','N-SAC','N-TD3','I-DDPG','I-SAC','I-TD3']
export const ERROR_TYPES = ['noise','drift_p','drift_n','bias_p','bias_n']
export const ERROR_PCTS = ['5.0','10.0','15.0','20.0']
export const HOUSEHOLDS = [1,3,5,9,12,14,16,17,18,25,26,33,36,37,45,48,52,55,56,57,59,63,64,73,76,78,88,91,92,95,97,100]
export const CLUSTERS = [0,1,2,3]

// ── Dataset split metadata ──
export const TRAIN_HOUSEHOLDS = {
  "0": [129,294,204,174,271,264],
  "1": [251,206,245,291,214,213],
  "2": [143,207,241,177,114,250],
  "3": [176,178,224,165,183,236]
}

export const TEST_HOUSEHOLDS = {
  "0": [1,56,36,3,64,9,95,52],
  "1": [5,76,73,14,48,26,59,16],
  "2": [12,17,37,92,91,88,63,78],
  "3": [55,33,25,57,18,100,45,97]
}

// All 300 household IDs — 1..300
export const ALL_HOUSEHOLDS = Array.from({length: 300}, (_, i) => i + 1)

// Flat lookup: householdId -> { role: 'train'|'test'|'unused', cluster: 0|1|2|3|null }
export const HH_META = (() => {
  const meta = {}
  for (let id = 1; id <= 300; id++) meta[id] = { role: 'unused', cluster: null }
  Object.entries(TRAIN_HOUSEHOLDS).forEach(([c, ids]) =>
    ids.forEach(id => { meta[id] = { role: 'train', cluster: parseInt(c) } })
  )
  Object.entries(TEST_HOUSEHOLDS).forEach(([c, ids]) =>
    ids.forEach(id => { meta[id] = { role: 'test', cluster: parseInt(c) } })
  )
  return meta
})()

// Time split constants (Ausgrid dataset)
export const DATE_DATASET_START = '2010-07-01'   // first date in raw Ausgrid data
export const DATE_TRAIN_END     = '2012-01-01'   // end of 1.5-year train window
export const DATE_VAL_END       = '2012-07-01'   // end of 0.5-year val window = start of test
export const DATE_TEST_START    = '2012-07-01'   // test period begins here
// Test period end varies per household — use the last available date in the CSV
```

---

### Components — what each one renders

**App.jsx** — sticky top tab bar with 5 tabs: Overview, Household, Clusters, Robustness, Digital Twin. Renders the active tab component. No routing needed, just useState for active tab.

**Overview.jsx**
- Hero stat bar: "Best agent: I-TD3 — 36.92% saving — AUD 1,263 mean annual cost"
- Horizontal BarChart (recharts) — all 14 agents sorted by mean cost ascending, left-to-right. Each bar coloured by STRATEGY_COLORS. XAxis = agent name, YAxis = AUD/year. Tooltip shows cost + saving %. Use ResponsiveContainer width="100%" height={420}.
- Legend strip below chart: colour swatch + strategy group name for each of the 5 groups.

**HouseholdDrilldown.jsx**
- Dropdown: select household from HOUSEHOLDS list. Default: 1.
- Cluster badge next to dropdown (e.g. "Cluster 0" in a coloured pill).
- Grouped BarChart: all 14 agents for that household, coloured by STRATEGY_COLORS. ReferenceLine at no_battery cost (dashed red, labelled "No battery baseline"). Tooltip shows cost + saving % vs that household's no_battery.

**ClusterAnalysis.jsx**
- 4 summary cards in a 2×2 grid. Each card: cluster ID, mean no_battery cost, mean I-TD3 cost, saving % (I-TD3 vs no_battery for that cluster).
- RadarChart below: 4 series (one per cluster), metrics = [rule_based, V-TD3, N-TD3, I-TD3] saving % vs no_battery. Use PolarGrid, PolarAngleAxis, Radar, Legend.

**RobustnessHeatmap.jsx**
- Agent selector dropdown: default I-TD3.
- 5×4 grid rendered as a custom CSS grid (not a recharts component — recharts has no native heatmap). Each cell = mean cost for that (error_type, error_pct) combination. Cell background colour interpolated from green (low degradation) to red (high degradation), computed as % change vs NO_ERR_MEANS[agent].
- Row headers = error types, column headers = severity %.
- Below grid: small LineChart showing cost vs severity for all 9 agents on the selected error type. Lets user compare robustness profiles at a glance.

**DigitalTwin.jsx**
- Status badge: polls GET /health every 10 seconds via useBackendHealth hook. Shows green "Backend online" or red "Backend offline".
- If offline: show offline message + copy button with the uvicorn run command.
- If online: simulation form with the following controls:

  **Household selector** — full dropdown of all 300 households, grouped into three optgroups:
  - "Test households (32)" — IDs from TEST_HOUSEHOLDS, labelled e.g. "HH 1 · Cluster 0 · TEST"
  - "Train households (24)" — IDs from TRAIN_HOUSEHOLDS, labelled e.g. "HH 129 · Cluster 0 · TRAIN"
  - "Other households (244)" — remaining IDs 1–300 not in either list, labelled "HH N · unused"
  Default selection: household 1.

  **Warning badges** — shown immediately when the user changes household or date, before they click Run:
  - If selected household is a TRAIN household → blue badge: "Training household — agent was trained on households from this cluster"
  - If selected household is unused → gray badge: "Unseen household — not used in any phase"
  - Test households show no household badge (expected use case)

  **Date picker** — single date input (type="date"):
  - Min: 2010-07-01 (dataset start)
  - Max: determined by the selected household's last available date (fetched from GET /household-range?id=N)
  - Default: 2012-07-01 (test period start)
  - Number of days slider: 1–30 days, default 1

  **Date period badge** — shown when date changes:
  - Date before 2012-01-01 → amber badge: "⚠ Training period — agent has seen this data, results may be optimistic"
  - Date 2012-01-01 to 2012-06-30 → amber badge: "⚠ Validation period — agent was tuned on this data"
  - Date 2012-07-01 or later → green badge: "✓ Test period — held-out data, results are unbiased"

  Badges stack vertically if both household and date badges are active.

  **Agent selector** — ERR_ALGOS only (9 forecast-aware agents). Default I-TD3.
  **Seed selector** — radio buttons or small dropdown: 1 2 3 4 5. Default 1. Label: "Seed (run)".
  **Error type selector** — none + ERROR_TYPES. Default none.
  **Severity slider** — 0–20%, disabled when error_type is none.

- On submit: POST /simulate with { household_id, start_date, n_days, agent, seed, error_type, error_pct }, show spinner, then render:
  - Result card: simulated period cost (AUD), annualised cost, saving % vs no-battery for that household
  - Period label: "Simulating HH {id} · {n_days} day(s) from {start_date} · {period badge} · {agent} seed {seed}"
  - ComposedChart (primary): Line for SoC (0–1, right YAxis), Bar for dispatch kW (left YAxis, green=charge positive, orange=discharge negative). XAxis = 30-min interval index. If n_days > 1, add a vertical ReferenceLine every 48 steps labelled "Day N". Background ReferenceArea for TOU periods: peak (red 0.08 opacity), shoulder (yellow 0.05 opacity), off-peak (gray 0.04 opacity).
  - ComposedChart (secondary, smaller): Bar for load_timeline (gray), Bar for pv_timeline (yellow), stacked or grouped — shows actual consumption vs generation for the simulated period.
  - Explanation panel: POST /explain with result, stream response into a <pre> element using fetch with ReadableStream.

**hooks/useBackendHealth.js**
```js
import { useState, useEffect } from 'react'
export function useBackendHealth() {
  const [online, setOnline] = useState(false)
  useEffect(() => {
    const check = async () => {
      try {
        const r = await fetch('/health', { signal: AbortSignal.timeout(3000) })
        setOnline(r.ok)
      } catch { setOnline(false) }
    }
    check()
    const id = setInterval(check, 10000)
    return () => clearInterval(id)
  }, [])
  return online
}
```

### Styling

Plain CSS in App.css. Use CSS variables:
```css
:root {
  --reactive: #888780;
  --vanilla:  #378ADD;
  --noise:    #1D9E75;
  --interval: #639922;
  --baseline: #D85A30;
  --bg:       #f8f8f6;
  --surface:  #ffffff;
  --border:   rgba(0,0,0,0.1);
  --text:     #2c2c2a;
  --muted:    #73726c;
}
```

Mobile responsive: single column below 640px. Tabs wrap to 2 rows on mobile. Cards go full width.

---

## Part B — FastAPI backend

### File structure

```
hems-backend/
├── main.py
├── data_config.py
├── agent_loader.py           ← checkpoint loading + inference (Claude Code writes this)
├── dist/                     ← built React app (auto-populated by npm run build)
├── hems_env.py               ← existing Gymnasium environment (provided by you)
├── agents/                   ← 45 checkpoint files, naming: {strategy}-{algo}-{seed}.pt
│   ├── i-td3-1.pt            ← Interval TD3 seed 1
│   ├── i-td3-2.pt            ← Interval TD3 seed 2
│   ├── i-td3-3.pt
│   ├── i-td3-4.pt
│   ├── i-td3-5.pt
│   ├── i-sac-1.pt ... i-sac-5.pt
│   ├── i-ddpg-1.pt ... i-ddpg-5.pt
│   ├── n-td3-1.pt  ... n-td3-5.pt
│   ├── n-sac-1.pt  ... n-sac-5.pt
│   ├── n-ddpg-1.pt ... n-ddpg-5.pt
│   ├── v-td3-1.pt  ... v-td3-5.pt
│   ├── v-sac-1.pt  ... v-sac-5.pt
│   └── v-ddpg-1.pt ... v-ddpg-5.pt
├── model_info.txt            ← architecture description — Claude Code reads this first
├── data/
│   ├── ausgrid_test.csv      ← full Ausgrid dataset (all 300 HH, 30-min intervals)
│   │                            columns: (index), customer_id, dt, load(kw), pv(kw), price
│   ├── no_err.csv
│   └── err.csv
└── requirements.txt
```

### Agent naming convention

The UI agent selector uses labels like "I-TD3" and "N-SAC". Map to filenames as:
```python
# In agent_loader.py
AGENT_FILE_MAP = {
    # agent_label -> file prefix (append -{seed}.pt)
    'I-TD3':  'i-td3',
    'I-SAC':  'i-sac',
    'I-DDPG': 'i-ddpg',
    'N-TD3':  'n-td3',
    'N-SAC':  'n-sac',
    'N-DDPG': 'n-ddpg',
    'V-TD3':  'v-td3',
    'V-SAC':  'v-sac',
    'V-DDPG': 'v-ddpg',
}

# CRITICAL: obs_dim depends on forecast style, not just algorithm
# I-* uses interval style -> obs_dim = 168
# V-* uses point style    -> obs_dim = 104
# N-* uses point style    -> obs_dim = 104  (noise is training-only, NOT a different obs format)
AGENT_STYLE_MAP = {
    'I-TD3': 'interval', 'I-SAC': 'interval', 'I-DDPG': 'interval',
    'N-TD3': 'point',    'N-SAC': 'point',    'N-DDPG': 'point',
    'V-TD3': 'point',    'V-SAC': 'point',    'V-DDPG': 'point',
}

AGENT_ALG_MAP = {
    'I-TD3': 'TD3',  'I-SAC': 'SAC',  'I-DDPG': 'DDPG',
    'N-TD3': 'TD3',  'N-SAC': 'SAC',  'N-DDPG': 'DDPG',
    'V-TD3': 'TD3',  'V-SAC': 'SAC',  'V-DDPG': 'DDPG',
}

def checkpoint_path(agent: str, seed: int) -> str:
    prefix = AGENT_FILE_MAP[agent]
    return f'agents/{prefix}-{seed}.pt'
```

### Dataset constants (also used in backend)

```python
# data_config.py — import this wherever needed
TRAIN_HOUSEHOLDS = {
    0: [129,294,204,174,271,264],
    1: [251,206,245,291,214,213],
    2: [143,207,241,177,114,250],
    3: [176,178,224,165,183,236],
}
TEST_HOUSEHOLDS = {
    0: [1,56,36,3,64,9,95,52],
    1: [5,76,73,14,48,26,59,16],
    2: [12,17,37,92,91,88,63,78],
    3: [55,33,25,57,18,100,45,97],
}

TRAIN_FLAT = [hh for ids in TRAIN_HOUSEHOLDS.values() for hh in ids]
TEST_FLAT  = [hh for ids in TEST_HOUSEHOLDS.values()  for hh in ids]

DATE_DATASET_START = '2010-07-01'
DATE_TRAIN_END     = '2012-01-01'
DATE_VAL_END       = '2012-07-01'   # = test period start

def hh_role(hh_id: int) -> str:
    if hh_id in TRAIN_FLAT: return 'train'
    if hh_id in TEST_FLAT:  return 'test'
    return 'unused'

def hh_cluster(hh_id: int) -> int | None:
    for c, ids in {**TRAIN_HOUSEHOLDS, **TEST_HOUSEHOLDS}.items():
        if hh_id in ids: return c
    return None

def date_period(date_str: str) -> str:
    if date_str < DATE_TRAIN_END: return 'train'
    if date_str < DATE_VAL_END:   return 'val'
    return 'test'
```

### main.py

```python
from fastapi import FastAPI, Query
from fastapi.staticfiles import StaticFiles
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from datetime import datetime, date, timedelta
import pandas as pd
import os
from data_config import *

app = FastAPI()

# Cache the dataset in memory on first load
_df: pd.DataFrame | None = None

def get_df() -> pd.DataFrame:
    global _df
    if _df is None:
        _df = pd.read_csv('data/ausgrid_test.csv', parse_dates=['dt'])
        # Actual CSV columns: (index), customer_id, dt, load(kw), pv(kw), price
        # Rename to internal names for convenience
        _df = _df.rename(columns={
            'customer_id': 'household_id',
            'dt':          'timestamp',
            'load(kw)':    'load_kw',
            'pv(kw)':      'pv_kw',
            'price':       'price',
        })
        _df['date_only'] = _df['timestamp'].dt.date.astype(str)
    return _df

# ── API routes (must be defined BEFORE static mount) ──

@app.get("/health")
async def health():
    return {"status": "ok", "timestamp": datetime.utcnow().isoformat()}

@app.get("/household-range")
async def household_range(id: int = Query(...)):
    """Return the available date range for a given household."""
    df = get_df()
    hh = df[df['household_id'] == id]
    if hh.empty:
        return {"min_date": DATE_DATASET_START, "max_date": DATE_DATASET_START}
    return {
        "min_date": hh['timestamp'].min().strftime('%Y-%m-%d'),
        "max_date": hh['timestamp'].max().strftime('%Y-%m-%d'),
        "role":     hh_role(id),
        "cluster":  hh_cluster(id),
    }

class SimulateRequest(BaseModel):
    household_id: int
    start_date:   str       # YYYY-MM-DD
    n_days:       int = 1   # 1–30
    agent:        str = "I-TD3"
    seed:         int = 1   # 1–5
    error_type:   str = "none"
    error_pct:    float = 0.0

@app.post("/simulate")
async def simulate(req: SimulateRequest):
    df = get_df()

    # ── 1. Filter household + date range ──
    start = pd.Timestamp(req.start_date)
    end   = start + timedelta(days=req.n_days)
    mask  = (df['household_id'] == req.household_id) & \
            (df['timestamp'] >= start) & (df['timestamp'] < end)
    hh_df = df[mask].sort_values('timestamp').reset_index(drop=True)

    if hh_df.empty:
        return {"error": f"No data found for household {req.household_id} from {req.start_date}"}

    n_steps = len(hh_df)

    # ── 2. Load checkpoint ──
    # agent_loader.py must implement load_policy(agent, seed) and get_action(policy, obs)
    # Claude Code writes agent_loader.py by reading hems_env.py and model_info.txt
    from agent_loader import load_policy, get_action
    policy = load_policy(req.agent, req.seed)

    # ── 3. Build initial environment state ──
    # hems_env.py is the authoritative source for obs construction and step logic
    # Claude Code reads hems_env.py to understand:
    #   - observation space structure (soc + load + pv + price + interval/point forecast)
    #   - how forecast is built from the raw data rows
    #   - action scaling and battery dynamics
    #   - reset() and step() signatures
    import importlib.util, sys
    spec = importlib.util.spec_from_file_location("hems_env", "hems_env.py")
    mod  = importlib.util.load_from_spec(spec)
    spec.loader.exec_module(mod)
    HEMSEnv = mod.HEMSEnv   # adjust class name to match actual hems_env.py

    env = HEMSEnv(
        data=hh_df,
        household_id=req.household_id,
        error_type=req.error_type if req.error_type != 'none' else None,
        error_pct=req.error_pct / 100.0,
    )
    obs, _ = env.reset()

    # ── 4. Run rollout ──
    soc_timeline      = []
    dispatch_timeline = []
    tou_rates         = []
    load_timeline     = []
    pv_timeline       = []
    grid_costs        = []
    baseline_costs    = []

    for step_idx in range(n_steps):
        action = get_action(policy, obs)
        obs, reward, terminated, truncated, info = env.step(action)

        soc_timeline.append(round(float(info.get('soc', 0.0)), 4))
        dispatch_timeline.append(round(float(info.get('dispatch_kw', 0.0)), 3))
        tou_rates.append(round(float(info.get('price', hh_df.loc[step_idx, 'price'])), 4))
        load_timeline.append(round(float(hh_df.loc[step_idx, 'load_kw']), 3))
        pv_timeline.append(round(float(hh_df.loc[step_idx, 'pv_kw']), 3))
        grid_costs.append(float(info.get('grid_cost', 0.0)))

        # No-battery baseline: pay for net import at spot price with no battery
        net = float(hh_df.loc[step_idx, 'load_kw']) - float(hh_df.loc[step_idx, 'pv_kw'])
        baseline_costs.append(max(0.0, net) * float(hh_df.loc[step_idx, 'price']) * 0.5)

        if terminated or truncated:
            break

    # ── 5. Compute costs ──
    period_cost    = round(sum(grid_costs), 4)
    baseline_period = round(sum(baseline_costs), 4)
    annual_factor  = 365.0 / req.n_days
    annual_cost    = round(period_cost    * annual_factor, 2)
    baseline_annual = round(baseline_period * annual_factor, 2)
    saving_pct     = round((baseline_annual - annual_cost) / baseline_annual * 100, 2) \
                     if baseline_annual > 0 else 0.0

    return {
        "household_id":       req.household_id,
        "household_role":     hh_role(req.household_id),
        "household_cluster":  hh_cluster(req.household_id),
        "start_date":         req.start_date,
        "n_days":             req.n_days,
        "period":             date_period(req.start_date),
        "agent":              req.agent,
        "seed":               req.seed,
        "error_type":         req.error_type,
        "error_pct":          req.error_pct,
        "n_steps":            len(soc_timeline),
        "period_cost":        period_cost,
        "annual_cost":        annual_cost,
        "baseline_annual":    baseline_annual,
        "saving_pct":         saving_pct,
        "soc_timeline":       soc_timeline,
        "dispatch_timeline":  dispatch_timeline,
        "tou_rates":          tou_rates,
        "load_timeline":      load_timeline,
        "pv_timeline":        pv_timeline,
    }

class ExplainRequest(BaseModel):
    household_id:   int
    household_role: str
    period:         str
    agent:          str
    seed:           int
    annual_cost:    float
    saving_pct:     float
    error_type:     str
    error_pct:      float
    n_days:         int
    start_date:     str

@app.post("/explain")
async def explain(req: ExplainRequest):
    # Replace stub with real Anthropic streaming call
    # Use system prompt from prompt_1_system_backend.md as system=
    async def generate():
        msg = (
            f"Household {req.household_id} ({req.household_role} set) "
            f"simulated with {req.agent} seed {req.seed} on {req.n_days} day(s) from {req.start_date} "
            f"({req.period} period): annualised cost AUD {req.annual_cost:.0f}, "
            f"saving {req.saving_pct:.1f}% vs no-battery. "
            f"Error: {req.error_type} at {req.error_pct}%. "
            f"[Replace with real Anthropic streaming call using prompt_1_system_backend.md as system=]"
        )
        for word in msg.split():
            yield word + " "
    return StreamingResponse(generate(), media_type="text/plain")

# ── Serve built React app (AFTER API routes) ──
if os.path.exists("dist"):
    app.mount("/", StaticFiles(directory="dist", html=True), name="static")
else:
    @app.get("/")
    async def root():
        return {"message": "Run 'npm run build' in hems-frontend to build the React app"}
```

### agent_loader.py

Claude Code writes this file by reading `hems_env.py` and `model_info.txt` first. The contract is two functions only — `load_policy` and `get_action` — so `main.py` never needs to import torch or tianshou directly.

```python
# agent_loader.py
# Claude Code: read model_info.txt and hems_env.py before writing this file.
# The goal is to load a Tianshou v1.2.0 policy from a .pt checkpoint
# and expose a clean get_action(policy, obs_array) -> float interface.

import torch
import numpy as np
import tianshou as ts

AGENT_FILE_MAP = {
    'I-TD3':  'i-td3',  'I-SAC':  'i-sac',  'I-DDPG': 'i-ddpg',
    'N-TD3':  'n-td3',  'N-SAC':  'n-sac',  'N-DDPG': 'n-ddpg',
    'V-TD3':  'v-td3',  'V-SAC':  'v-sac',  'V-DDPG': 'v-ddpg',
}

_policy_cache: dict = {}

def load_policy(agent: str, seed: int):
    """Load and cache a policy from checkpoint. Returns a Tianshou policy object."""
    key = f"{agent}-{seed}"
    if key in _policy_cache:
        return _policy_cache[key]

    path = f"agents/{AGENT_FILE_MAP[agent]}-{seed}.pt"

    # Determine forecast style for this agent — CRITICAL for correct obs_dim
    # I-* -> interval (obs_dim=168), V-* and N-* -> point (obs_dim=104)
    style = AGENT_STYLE_MAP[agent]
    alg   = AGENT_ALG_MAP[agent]

    # Build a minimal dummy env with the correct style to get obs/act dims
    # Use the first available customer df (any will do — just needs correct shape)
    # Claude Code: read hems_env.py and replicate _build_env() from test_samp_interval.py
    # Key config values (all verified from test scripts and model_info.txt):
    #   horizon_hours=16, style=style, interval_pct=0.10
    #   include_pv=True, include_load=True, include_price=True
    #   include_tod=True, include_dow=True, include_doy=False
    #   battery: capacity=13.5, p_ch=p_dis=4.6, eta_ch=eta_dis=1.0, soc_min=0.10, soc_max=0.90
    dummy_env = _build_dummy_env(style)
    policy, _ = build_policy(dummy_env, alg, device="cpu")
    loaded     = torch.load(path, map_location="cpu")
    policy.load_state_dict(loaded["policy"])   # key is "policy", not the full dict
    policy.eval()

def get_action(policy, obs: np.ndarray) -> float:
    """Run one forward pass. Returns scalar action in [-1, 1]."""
    with torch.no_grad():
        obs_tensor = torch.FloatTensor(obs).unsqueeze(0)
        batch = ts.data.Batch(obs=obs_tensor, info={})
        result = policy.forward(batch)
        action = result.act.squeeze().item()
    return float(np.clip(action, -1.0, 1.0))
```

```
fastapi
uvicorn[standard]
torch
tianshou==1.2.0
gymnasium
numpy
pandas
anthropic
python-dotenv
```

---

## Part C — Cloudflare Tunnel setup (setup_tunnel.sh)

```bash
#!/bin/bash
# Run ONCE on Mac Mini to create a permanent public URL
# Prerequisites: brew install cloudflare/cloudflare/cloudflared

echo "=== Step 1: Login to Cloudflare (opens browser) ==="
cloudflared tunnel login

echo "=== Step 2: Create tunnel ==="
cloudflared tunnel create hems-twin

echo "=== Step 3: Write config ==="
TUNNEL_ID=$(cloudflared tunnel list | grep hems-twin | awk '{print $1}')
mkdir -p ~/.cloudflared
cat > ~/.cloudflared/config.yml << EOF
tunnel: $TUNNEL_ID
credentials-file: /Users/$USER/.cloudflared/$TUNNEL_ID.json
ingress:
  - service: http://localhost:8000
EOF

echo ""
echo "=== Setup complete ==="
echo "Start your server: cd hems-backend && uvicorn main:app --host 0.0.0.0 --port 8000"
echo "Start tunnel:      cloudflared tunnel run hems-twin"
echo "Your public URL:   check 'cloudflared tunnel info hems-twin' for the URL"
```

---

## Part D — README.md

Document the full workflow:

```markdown
# HEMS Dashboard

## First-time setup

### 1. Build the frontend
cd hems-frontend
npm install
npm run build
# This outputs built files to hems-backend/dist/

### 2. Install Python dependencies
cd hems-backend
pip install -r requirements.txt

### 3. Set up Cloudflare Tunnel (once only)
chmod +x setup_tunnel.sh
./setup_tunnel.sh

## Running locally (dev mode with hot reload)
cd hems-frontend && npm run dev     # React dev server on :5173 with API proxy
cd hems-backend  && uvicorn main:app --reload --port 8000

## Running for public access
cd hems-frontend && npm run build   # rebuild after any frontend changes
cd hems-backend  && uvicorn main:app --host 0.0.0.0 --port 8000
cloudflared tunnel run hems-twin    # in a separate terminal

## Rebuild after frontend changes
cd hems-frontend && npm run build
# No need to restart uvicorn — FastAPI serves dist/ directly
```

---

## Deliverables checklist

- [ ] hems-frontend/ — full Vite + React project, all 5 tabs working with baked-in data
- [ ] hems-backend/main.py — FastAPI with /health, /household-range, /simulate, /explain, serves dist/
- [ ] hems-backend/data_config.py — household split + date constants, importable everywhere
- [ ] hems-backend/agent_loader.py — checkpoint loading + inference (written after reading hems_env.py + model_info.txt)
- [ ] hems-backend/requirements.txt
- [ ] setup_tunnel.sh
- [ ] README.md

## Important constraints

- API routes in main.py MUST be defined before the StaticFiles mount
- During npm run dev, the Vite proxy handles all four API routes — no CORS config needed
- After npm run build, everything is on the same origin — no CORS needed in FastAPI either
- The Ausgrid CSV is loaded once into memory (get_df()) with column rename at load time: load(kw)→load_kw, pv(kw)→pv_kw, customer_id→household_id, dt→timestamp
- Claude Code MUST read hems_env.py and model_info.txt before writing agent_loader.py — obs_dim, hidden_sizes, and policy class come from those files
- Checkpoint files named {strategy}-{algo}-{seed}.pt (e.g. i-td3-1.pt) — AGENT_FILE_MAP handles label→filename mapping
- _policy_cache in agent_loader.py prevents reloading checkpoints on every request
- /simulate returns load_timeline and pv_timeline so the frontend secondary chart needs no extra API call
- Warning badges computed in frontend from HH_META and date constants — no backend call needed
- /household-range must be called when household selector changes to set date picker max correctly
- Never read CSV files at runtime in the frontend — all results data is in dashboardData.js
```
