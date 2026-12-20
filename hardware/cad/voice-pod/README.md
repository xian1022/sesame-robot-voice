# Sesame R8 機構與 3D 圖檔

[整機 GLB](models/Sesame.glb) · [爆炸 GLB](../../../docs/assembly-r8/Sesame-R8-Exploded.glb) · [線束 GLB](../../../docs/assembly-r8/Sesame-R8-Cables.glb) · [互動檢視](../../../docs/assembly-r8/Sesame-R8-Viewer.html)

![R8 組裝與三視圖](preview.png)

## 選擇檔案

- 看整機、固定點及走線請用上方 GLB。下載 HTML 後可以旋轉或單獨檢視線束。[電子件](models/Electronics.glb) 和 [元件外形表](models/catalog.json) 是中間裝配參考，未包含最終活動線。
- 切片用 [R8 列印包](../../../print-package/README.md)。共 16 款，15 印兩件。R7 升級只換 01、02、16，並依 [穿線圖](../../../docs/assembly-r8/09-Wiring.png) 調整固定點。
- [裝配座標 STL](../../printing/stl/voice-pod/) 包含 01–06、15、16。X 負向朝前，Y 向上，Z 正向朝機器人左側，單位 mm。原作 v122 STEP 和 Fusion 檔保留作參考。R8 可修改設計見下方參數檔。
- [BOM](../../bom/voice-control-bom.md) · [審核限制](../../../docs/assembly-r8/README.md) · [模型、動作及檢查原始檔](../../../docs/assembly-r8/source/)

## 重建裝配座標的八款零件

在專案根目錄執行下列命令，輸出至獨立目錄。保留原作內框、底蓋和兩種上蓋來源檔，產生器會直接讀取。

```sh
python -m pip install numpy trimesh manifold3d
python hardware/cad/voice-pod/voice_pod.py build/r8-stl
```

[voice_pod.py](voice_pod.py) 產生上蓋、底座、耳蓋和停止鍵壓條。[carrier.py](carrier.py) 產生內框、底蓋、兩板共用的固定座和腹盒。01、02 中槽截面 6.70 × 4.85 mm，配合 12 芯、每芯外徑 1.15 mm 的模型。供電和 PWM 另走前槽。實際外徑、端子、出線方向與最小彎曲半徑須試裝確認。

重新產生 STL 不會自動更新組裝 GLB 或動作資料。若調整尺寸，請同步 [R8 原始檔](../../../docs/assembly-r8/source/) 並重跑裝配與運動檢查。
