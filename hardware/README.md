# EvvStreamRx-Lyra hardware contract

`components.csv`と`connections.csv`が部品と配線、`gpio.csv`と`spi.csv`がアプリの実行設定、
`interfaces.csv`がdriver・電気的条件の正本です。手書きJSONは持ちません。
`gar hw validate --json`はCSVから`.gar/hardware-contract/`へJSONを導出し、Target capabilityと照合します。

実機とシミュレータには同一CSVを同梱し、起動のたびに共通のprocessが直接読みます。
`environment.csv`はアプリの変数名とCSV行・列への参照だけを持ち、番号を複写しません。
GPIOは既存の実機契約のDC/RST=3/2、A/B/SW=8/9/10、SPIは既存実機起動値の10MHzに統一しました。
仮想deviceは同じ番号・device pathを提供します。シミュレータ専用の番号表はありません。
デバウンス0はsimulatorの起動processで指定します。明示した永続設定のoverrideは保持します。
今回、実機の動作・電気的条件の追加評価は行っていません。

## KY-040の初期化パラメーター

物理ターゲットの起動処理は`GAR_ENC_DEBOUNCE_US=1000`（要求値1ミリ秒）を初期値とします。
環境変数で機種ごとに変更でき、0で無効にできます。シミュレータは明示的に0を指定します。
値はCLK・DT・SWのGPIO入力に渡し、アプリのクリック数や番号判定の規則は変更しません。
この初期値の実機確認済み対象は別ProductのLyra Zero Wです。このProductの物理ボードでは
未確認のため、高速回転を含めて追従性を確認してから導入してください。
native版はGPIO確保時に設定します。旧Python版を単体で使う場合は、gar-toolsの共有`gar_gpio_debounce.py`も用意します。
