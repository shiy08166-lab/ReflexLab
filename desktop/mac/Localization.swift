import Foundation

enum InterfaceLanguage: String, CaseIterable {
  case english = "en", simplified = "zh-Hans", traditional = "zh-Hant"
  case japanese = "ja", spanish = "es"

  var label: String {
    switch self {
    case .english: return "English"
    case .simplified: return "简体中文"
    case .traditional: return "繁體中文"
    case .japanese: return "日本語"
    case .spanish: return "Español"
    }
  }

  static func saved(in defaults: UserDefaults = .standard) -> Self {
    if let id = defaults.string(forKey: "InterfaceLanguage"), let choice = Self(rawValue: id) {
      return choice
    }
    // Honor the explicit setting from the two-language panel on upgrade.
    return defaults.bool(forKey: "Chinese") ? .simplified : .english
  }

  static func isDrag(_ goal: String) -> Bool {
    let lower = goal.lowercased()
    return lower.hasPrefix("drag ") || lower.hasPrefix("arrastra ")
      || (goal.hasPrefix("从") && goal.contains("逐个拖到"))
      || (goal.hasPrefix("從") && goal.contains("逐一拖到"))
      || (lower.hasPrefix("finderから") && goal.contains("ドラッグ"))
  }
}

// One entry per message. A missing translation is a compile-time error.
struct Phrase {
  private let en, simplified, traditional, ja, es: String

  init(_ en: String, _ simplified: String, _ traditional: String, _ ja: String, _ es: String) {
    self.en = en
    self.simplified = simplified
    self.traditional = traditional
    self.ja = ja
    self.es = es
  }

  func value(_ language: InterfaceLanguage) -> String {
    switch language {
    case .english: return en
    case .simplified: return simplified
    case .traditional: return traditional
    case .japanese: return ja
    case .spanish: return es
    }
  }

  static func switching(_ value: String, from old: InterfaceLanguage, to new: InterfaceLanguage,
                        among choices: [Phrase]) -> String {
    choices.first { $0.value(old) == value }?.value(new) ?? value
  }

  static let examples: [Phrase] = [.appleGoal, .bookGoal, .boardsGoal, .partsGoal, .dragGoal, .authorsGoal]
  static let warnings: [Phrase] = [.bundledUnavailable, .engineUnavailable, .invalidReply, .checkPermissions]

  // Sample commands
  static let appleGoal = Phrase(
    "Search Apple for iPhone, filter Accessories and open the first result",
    "在苹果官网搜索 iPhone，筛选配件，打开第一项",
    "在蘋果官網搜尋 iPhone，篩選配件，打開第一項",
    "Appleで「iPhone」を検索し、アクセサリで絞り込み、最初の結果を開く",
    "Busca iPhone en Apple, filtra por accesorios y abre el primer resultado")
  static let bookGoal = Phrase(
    "Find Python on Sanmin, filter Traditional Chinese books and open the second result",
    "在三民书局搜索 Python，筛选繁体书，打开第二本",
    "在三民書局搜尋 Python，篩選繁體書，打開第 2 本",
    "三民書局で「Python」を検索し、繁体字の本で絞り込み、2番目の結果を開く",
    "Busca Python en Sanmin, filtra por libros en chino tradicional y abre el segundo resultado")
  static let boardsGoal = Phrase(
    "On Arduino, search for “uno”, filter by “Board” and open “Arduino Uno Rev3”",
    "在 Arduino 搜索“uno”，筛选“Board”，打开“Arduino Uno Rev3”",
    "在 Arduino 搜尋「uno」，篩選「Board」，打開「Arduino Uno Rev3」",
    "Arduinoで「uno」を検索し、「Board」で絞り込み、「Arduino Uno Rev3」を開く",
    "En Arduino, busca «uno», filtra por «Board» y abre «Arduino Uno Rev3»")
  static let partsGoal = Phrase(
    "On Adafruit, search for “keyboard”, filter by “Mechanical Keyboards” and open “Anodized Aluminum Metal Keyboard Plate for 60% / GH60 Cases”",
    "在 Adafruit 搜索“keyboard”，筛选“Mechanical Keyboards”，打开“Anodized Aluminum Metal Keyboard Plate for 60% / GH60 Cases”",
    "在 Adafruit 搜尋「keyboard」，篩選「Mechanical Keyboards」，打開「Anodized Aluminum Metal Keyboard Plate for 60% / GH60 Cases」",
    "Adafruitで「keyboard」を検索し、「Mechanical Keyboards」で絞り込み、「Anodized Aluminum Metal Keyboard Plate for 60% / GH60 Cases」を開く",
    "En Adafruit, busca «keyboard», filtra por «Mechanical Keyboards» y abre «Anodized Aluminum Metal Keyboard Plate for 60% / GH60 Cases»")
  static let dragGoal = Phrase(
    "Drag Ocean.txt, Pine.txt, Coral.txt from Finder to RL-List in TextEdit.",
    "从 Finder 的 RL-Files 窗口依次把 Ocean.txt、Pine.txt、Coral.txt 逐个拖到右侧文本编辑的 RL-List 文稿末尾。",
    "從 Finder 的 RL-Files 視窗依序將 Ocean.txt、Pine.txt、Coral.txt 逐一拖到「文字編輯」的 RL-List 文件末尾。",
    "FinderからOcean.txt、Pine.txt、Coral.txtを順番にテキストエディットのRL-Listの末尾にドラッグする。",
    "Arrastra Ocean.txt, Pine.txt, Coral.txt desde Finder al final de RL-List en TextEdit.")
  static let authorsGoal = Phrase(
    "On Project Gutenberg, search for “austen”, filter by “Authors” and open “Austen, Jane” with heading “Books by Austen, Jane”",
    "在 Project Gutenberg 搜索“austen”，筛选“Authors”，打开“Austen, Jane”，确认标题为“Books by Austen, Jane”",
    "在 Project Gutenberg 搜尋「austen」，篩選「Authors」，打開「Austen, Jane」，確認標題為「Books by Austen, Jane」",
    "Project Gutenbergで「austen」を検索し、「Authors」で絞り込み、「Austen, Jane」を開き、見出しが「Books by Austen, Jane」であることを確認する",
    "En Project Gutenberg, busca «austen», filtra por «Authors» y abre «Austen, Jane» con el encabezado «Books by Austen, Jane»")

  // Desktop controls and activity
  static let verifyManually = Phrase(
    "Complete the website check yourself, then resume. No input will be sent while paused.",
    "请手动完成网页验证，再点继续。暂停期间不会发送输入。",
    "請自行完成網站驗證後再繼續。暫停期間不會送出操作。",
    "サイトの確認を手動で済ませてから再開してください。一時停止中は操作しません。",
    "Completa la verificación del sitio y reanuda la tarea. Durante la pausa no se envían acciones.")
  static let inputDetected = Phrase(
    "Input detected. Resume when ready.",
    "检测到其他输入。准备好后再继续。",
    "偵測到其他輸入。準備好後再繼續。",
    "入力を検出しました。準備ができたら再開してください。",
    "Se detectó actividad. Reanuda cuando quieras.")
  static let monitorStopped = Phrase(
    "Input monitoring stopped. Check permissions before resuming.",
    "输入监听已中断。请确认权限后再继续。",
    "輸入監控已中斷。請檢查權限後再繼續。",
    "入力監視が停止しました。権限を確認してから再開してください。",
    "Se detuvo la supervisión de entrada. Comprueba los permisos antes de reanudar.")
  static let pointerChanged = Phrase(
    "Pointer position changed. Check the file before resuming.",
    "鼠标位置有变化。请核对文件后再继续。",
    "滑鼠位置已改變。請確認檔案後再繼續。",
    "ポインタが移動しました。ファイルを確認してから再開してください。",
    "El puntero se ha movido. Comprueba el archivo antes de reanudar.")
  static let focusLost = Phrase(
    "Finder lost focus. Check the sample window before resuming.",
    "访达失去焦点。请确认样例窗口后再继续。",
    "Finder 不在最前方。請確認範例視窗後再繼續。",
    "Finder が非アクティブです。サンプルのウィンドウを確認してから再開してください。",
    "Finder perdió el foco. Revisa la ventana de prueba antes de reanudar.")
  static let checkBoth = Phrase(
    "Check that both sample windows are visible before resuming.",
    "请确认两个样例窗口都可见后再继续。",
    "請確認兩個範例視窗都可見後再繼續。",
    "両方のサンプルウィンドウが見える状態で再開してください。",
    "Comprueba que ambas ventanas estén visibles antes de reanudar.")
  static let takeover = Phrase(
    "You have control. Bring the task window forward and resume when ready.",
    "已交给你操作。请把任务窗口切回前台，准备好后再继续。",
    "已交由你控制。請將任務視窗移到最前方後再繼續。",
    "操作を引き継ぎました。タスクのウィンドウを手前に出してから再開してください。",
    "Tienes el control. Pon la ventana de la tarea en primer plano y reanuda cuando quieras.")
  static let setup = Phrase("Trial setup", "试用设置", "試用設定", "初期設定", "Configurar")
  static let reports = Phrase(
    "Show local reports",
    "查看本地报告",
    "檢視本機報告",
    "ローカルレポートを表示",
    "Ver informes locales")
  static let quitApp = Phrase(
    "Quit ReflexLab",
    "退出 ReflexLab",
    "結束 ReflexLab",
    "ReflexLab を終了",
    "Salir de ReflexLab")
  static let settings = Phrase("Settings", "设置", "設定", "設定", "Ajustes")
  static let hidePanel = Phrase("Hide panel", "隐藏面板", "隱藏面板", "パネルを隠す", "Ocultar panel")
  static let pointer = Phrase("Pointer", "鼠标", "指標", "ポインタ", "Puntero")
  static let catalogPointer = Phrase(
    "Catalog pointer",
    "目录鼠标模式",
    "目錄指標",
    "カタログのポインタ",
    "Puntero de catálogo")
  static let browser = Phrase("Browser", "浏览器", "瀏覽器", "ブラウザ", "Navegador")
  static let slow = Phrase("Slow", "慢速", "慢速", "低速", "Lento")
  static let normal = Phrase("Normal", "标准", "標準", "標準", "Normal")
  static let fast = Phrase("Fast", "快速", "快速", "高速", "Rápido")
  static let rapid = Phrase("Rapid", "极速", "極速", "最速", "Máximo")
  static let rapidHint = Phrase(
    "Rapid is for prepared Finder drags. Move or type to take over.",
    "极速仅用于准备好的 Finder 拖拽。移动鼠标或输入即可接管。",
    "極速僅限已準備的 Finder 拖曳。移動滑鼠或輸入即可接管。",
    "最速は準備済みの Finder ドラッグ専用です。マウス移動や入力で操作を引き継げます。",
    "Máximo solo para arrastres preparados en Finder. Mueve el ratón o escribe para tomar el control.")
  static let speedHint = Phrase(
    "Choose a speed for native catalog clicks or a Finder drag.",
    "选择速度即可使用原生点击或准备 Finder 拖拽。",
    "請選擇原生目錄點擊或 Finder 拖曳的速度。",
    "カタログのクリックや Finder のドラッグ速度を選んでください。",
    "Elige la velocidad de los clics en el catálogo o del arrastre en Finder.")
  static let takeoverHint = Phrase(
    "Move the mouse or type to take over. Resume with ⌃⌥P.",
    "移动鼠标或输入即可接管。按 ⌃⌥P 继续。",
    "移動滑鼠或輸入即可接管。按 ⌃⌥P 繼續。",
    "マウス移動か入力で操作を引き継ぎ、⌃⌥P で再開します。",
    "Mueve el ratón o escribe para tomar el control. Reanuda con ⌃⌥P.")
  static let prompt = Phrase(
    "Enter a search or Finder drag",
    "输入搜索或 Finder 拖拽指令",
    "輸入搜尋或 Finder 拖曳指令",
    "検索または Finder のドラッグを入力",
    "Indica una búsqueda o un arrastre de Finder")
  static let task = Phrase("Task", "操作指令", "任務", "タスク", "Tarea")
  static let paused = Phrase("Paused", "已暂停", "已暫停", "一時停止中", "En pausa")
  static let planning = Phrase("Planning", "模型规划中", "規劃中", "計画中", "Planificando")
  static let choosing = Phrase("Choosing", "模型决策中", "決策中", "選択中", "Eligiendo")
  static let dragging = Phrase("Dragging files", "正在拖拽", "正在拖曳檔案", "ドラッグ中", "Arrastrando")
  static let waitingPage = Phrase("Waiting for page", "正在等待网页", "正在等候網頁", "ページ待機中", "Esperando la página")
  static let opening = Phrase(
    "Opening Chrome",
    "正在启动 Chrome",
    "正在開啟 Chrome",
    "Chrome を起動中",
    "Abriendo Chrome")
  static let resume = Phrase("Resume", "继续", "繼續", "再開", "Reanudar")
  static let pause = Phrase("Pause", "暂停", "暫停", "一時停止", "Pausar")
  static let stop = Phrase("Stop", "停止", "停止", "停止", "Detener")
  static let sanmin = Phrase("Sanmin", "三民书局", "三民書局", "三民書局", "Sanmin")
  static let dragSample = Phrase(
    "Use drag example",
    "填入拖拽示例",
    "填入拖曳範例",
    "ドラッグ例を使う",
    "Usar ejemplo de arrastre")
  static let prepareDrag = Phrase(
    "Prepare Finder drag…",
    "准备 Finder 拖拽…",
    "準備 Finder 拖曳…",
    "Finder のドラッグを準備…",
    "Preparar arrastre en Finder…")
  static let more = Phrase("More", "更多", "更多", "その他", "Más")
  static let runModels = Phrase("Run with models", "模型运行", "使用模型執行", "モデルで実行", "Usar modelos")
  static let run = Phrase("Run", "运行", "執行", "実行", "Ejecutar")
  static let tryTask = Phrase("Try a task", "示例任务", "試試範例", "タスクを試す", "Prueba una tarea")
  static let verified = Phrase("Verified", "已核验", "驗證通過", "検証済み", "Verificado")
  static let stopped = Phrase("Stopped", "已停止", "已停止", "停止済み", "Detenida")
  static let attention = Phrase("Needs attention", "未完成", "需要處理", "要確認", "Revisar")
  static let active = Phrase("In progress", "执行中", "執行中", "実行中", "En curso")
  static let drag = Phrase("Drag", "拖拽", "拖曳", "ドラッグ", "Arrastrar")
  static let search = Phrase("Search", "搜索", "搜尋", "検索", "Buscar")
  static let filter = Phrase("Filter", "筛选", "篩選", "絞り込み", "Filtrar")
  static let openPage = Phrase("Open", "打开", "開啟", "開く", "Abrir")
  static let resultNumber = Phrase("Result #{n}", "第 {n} 项", "第 {n} 項", "{n} 番目の結果", "Resultado {n}")
  static let copied = Phrase("Copied", "已复制", "已複製", "コピー済み", "Copiado")
  static let copyLink = Phrase("Copy link", "复制链接", "複製連結", "リンクをコピー", "Copiar enlace")
  static let controlKeys = Phrase(
    "⌃⌥P  Pause / resume     ⌃⌥S  Stop",
    "⌃⌥P  暂停或继续     ⌃⌥S  停止",
    "⌃⌥P  暫停或繼續     ⌃⌥S  停止",
    "⌃⌥P  一時停止・再開     ⌃⌥S  停止",
    "⌃⌥P  Pausar o reanudar     ⌃⌥S  Detener")
  static let shortcutBusy = Phrase(
    "Use the panel controls. A shortcut is busy.",
    "快捷键被占用，请使用面板按钮。",
    "快捷鍵衝突，請使用面板按鈕。",
    "ショートカットが使用中です。パネルで操作してください。",
    "Atajo en uso. Usa los controles del panel.")
  static let dragReady = Phrase("Finder drag ready", "拖拽已就绪", "Finder 拖曳已就緒", "ドラッグ準備完了", "Arrastre listo")
  static let dragRoute = Phrase(
    "Finder → TextEdit",
    "访达 → 文本编辑",
    "Finder → 文字編輯",
    "Finder → テキストエディット",
    "Finder → TextEdit")
  static let connected = Phrase(
    "Chrome connected",
    "Chrome 已连接",
    "Chrome 已連線",
    "Chrome 接続済み",
    "Chrome conectado")
  static let opensOnRun = Phrase(
    "Chrome opens on run",
    "运行时打开 Chrome",
    "執行時開啟 Chrome",
    "実行時に Chrome を起動",
    "Chrome al ejecutar")
  static let samples = Phrase("Samples only", "仅样本", "僅限範例", "サンプルのみ", "Solo muestras")
  static let isolated = Phrase(
    "Isolated · Read-only",
    "隔离 · 只读",
    "隔離 · 唯讀",
    "隔離 · 閲覧のみ",
    "Aislado · Lectura")
  static let readOnly = Phrase("Read-only", "只读浏览", "唯讀", "閲覧のみ", "Solo lectura")
  static let mcpReady = Phrase("MCP ready", "MCP 已授权", "MCP 已授權", "MCP 許可済み", "MCP listo")
  static let desktopReady = Phrase("Desktop ready", "桌面已授权", "桌面已授權", "デスクトップ許可済み", "Panel listo")
  static let onDemand = Phrase("On demand", "按需决策", "按需決策", "必要時", "A demanda")
  static let models = Phrase("Models", "模型", "模型", "モデル", "Modelos")
  static let localCount = Phrase(" · Local ", " · 本地 ", " · 本機 ", " · ローカル ", " · Local ")
  static let planCount = Phrase("Plan ", "规划 ", "規劃 ", "計画 ", "Plan ")
  static let choiceCount = Phrase(" · Decisions ", " · 决策 ", " · 決策 ", " · 判定 ", " · Decisiones ")
  static let showPanel = Phrase("Show  ⌃⌥R", "唤醒  ⌃⌥R", "顯示  ⌃⌥R", "表示  ⌃⌥R", "Mostrar  ⌃⌥R")
  static let useMenu = Phrase("Use menu bar", "使用菜单栏", "使用選單列", "メニューバーで表示", "Usa la barra de menús")

  // Trial setup and provider configuration
  static let chooseChrome = Phrase(
    "Choose Google Chrome for Testing.app",
    "选择 Google Chrome for Testing.app",
    "選擇 Google Chrome for Testing.app",
    "Google Chrome for Testing.app を選択",
    "Selecciona Google Chrome for Testing.app")
  static let hide = Phrase("Hide", "隐藏", "隱藏", "隠す", "Ocultar")
  static let tryIt = Phrase("Try it", "体验", "體驗", "試す", "Probar")
  static let working = Phrase("Working…", "正在处理…", "處理中…", "処理中…", "Procesando…")
  static let quit = Phrase("Quit", "退出", "結束", "終了", "Salir")
  static let openPanel = Phrase("Open task panel", "打开操作面板", "開啟操作面板", "タスクパネルを開く", "Abrir panel de tareas")
  static let startLocal = Phrase(
    "Start with a local test",
    "从本地测试开始",
    "從本機測試開始",
    "ローカルテストから始める",
    "Empieza con una prueba local")
  static let practiceHelp = Phrase(
    "Run four practice tasks with twelve simulated choices. Nothing is clicked on your Mac. No browser, permissions or API keys are needed.",
    "用 4 项练习测试 12 次模拟选择。不会点击真实桌面，也无需浏览器、系统权限或 API Key。",
    "執行四個練習任務，共十二次模擬選擇。不會點擊 Mac 上的項目，無需瀏覽器、權限或 API 金鑰。",
    "4 タスク、12 回の選択をシミュレーションします。Mac 上のクリックは発生せず、ブラウザ、権限、API キーも不要です。",
    "Simula doce decisiones en cuatro tareas sin hacer clic en el Mac. No necesitas navegador, permisos ni claves API.")
  static let offlineTest = Phrase(
    "Run offline test",
    "运行离线测试",
    "執行離線測試",
    "オフラインテストを実行",
    "Ejecutar prueba local")
  static let explore3D = Phrase(
    "Explore the 3D results",
    "查看 3D 实测结果",
    "探索 3D 實測結果",
    "3D の測定結果を見る",
    "Explorar resultados 3D")
  static let exploreHelp = Phrase(
    "Rotate the matched parts and compare two measured runs. The report opens in your default browser and works offline.",
    "旋转模型，对比两轮实测数据。报告用默认浏览器打开，无需网络。",
    "旋轉對應零件，比較兩次實測。報告會在預設瀏覽器開啟，可離線使用。",
    "対応する部品を回転して 2 回の測定結果を比較します。標準ブラウザでオフラインでも閲覧できます。",
    "Gira las piezas equivalentes y compara dos mediciones. El informe se abre en tu navegador y funciona sin conexión.")
  static let openExplorer = Phrase(
    "Open benchmark explorer",
    "打开交互报告",
    "開啟測試報告",
    "ベンチマークを開く",
    "Abrir informe interactivo")
  static let liveHelp = Phrase(
    "For a real read-only search, set up a browser first. Cloud samples and Codex are independent options.",
    "如需真实只读搜索，请先配置浏览器。云端示例和 Codex 可单独选用。",
    "如要實際搜尋，請先設定瀏覽器。雲端範例和 Codex 可分別選用。",
    "実際の検索にはブラウザの設定が必要です。クラウドの練習と Codex は個別に選べます。",
    "Configura el navegador para búsquedas reales de solo lectura. Las pruebas con modelos y Codex son opcionales e independientes.")
  static let chooseBrowser = Phrase("Choose a browser", "选择浏览器", "選擇瀏覽器", "ブラウザを選ぶ", "Elegir navegador")
  static let switchBrowser = Phrase(
    "Finish any tasks and quit the previous browser before switching. Only one browser can be active.",
    "切换前请结束任务并退出原浏览器。一次仅启用一个浏览器。",
    "切換前請先完成任務並結束原本的瀏覽器。一次僅能使用一個瀏覽器。",
    "切り替える前にタスクを終え、現在のブラウザを終了してください。同時に使えるのは 1 つです。",
    "Termina las tareas y cierra el navegador anterior antes de cambiar. Solo puedes usar uno a la vez.")
  static let regularChrome = Phrase(
    "For Apple US and Sanmin only. This registers a per-user native host in Chrome. Sites can see your existing sign-in state. Existing host registrations are preserved.",
    "仅支持苹果美国官网和三民书局。将为当前用户注册 Chrome 本机通信程序。网站可能使用现有登录状态。已有注册不会被覆盖。",
    "僅支援 Apple 美國官網和三民書局。會為目前使用者註冊 Chrome 原生主機。網站能辨識你的登入狀態。既有註冊將保留。",
    "Apple 米国サイトと三民書局に対応します。現在のユーザーに Chrome のネイティブホストを登録します。ログイン状態はサイトに伝わります。既存の登録は保持されます。",
    "Solo Apple EE. UU. y Sanmin. Registra el host nativo de Chrome para tu usuario. Los sitios pueden ver tu sesión iniciada. Se conservan los registros existentes.")
  static let registerChrome = Phrase(
    "Register Chrome host",
    "注册 Chrome 通信程序",
    "註冊 Chrome 主機",
    "Chrome ホストを登録",
    "Registrar host de Chrome")
  static let loadUnpacked = Phrase(
    "Open chrome://extensions in Chrome. Turn on Developer mode and choose Load unpacked. Press ⇧⌘G and paste the extension folder. Leave Chrome open.",
    "在 Chrome 打开 chrome://extensions，启用开发者模式，选择「加载已解压的扩展程序」。按 ⇧⌘G 粘贴扩展目录并保持 Chrome 打开。",
    "開啟 chrome://extensions，啟用開發人員模式，按「載入未封裝項目」。按 ⇧⌘G 貼上擴充功能資料夾路徑。請保持 Chrome 開啟。",
    "chrome://extensions を開き、デベロッパーモードを有効にして「パッケージ化されていない拡張機能を読み込む」を選びます。⇧⌘G でパスを貼り付け、Chrome を開いたままにします。",
    "Abre chrome://extensions, activa el modo de desarrollador y elige Cargar descomprimida. Pulsa ⇧⌘G y pega la ruta de la extensión. Deja Chrome abierto.")
  static let copyFolder = Phrase(
    "Copy folder path",
    "复制扩展目录",
    "複製資料夾路徑",
    "フォルダーのパスをコピー",
    "Copiar ruta de carpeta")
  static let dedicatedChrome = Phrase(
    "Recommended for all five sites and optional pointer controls. Select the official Apple Silicon app. ReflexLab registers the extension in a separate testing profile.",
    "推荐此模式，可使用全部五个网站及可选原生鼠标。请选择官方 Apple 芯片版应用。扩展使用独立测试配置。",
    "建議使用此選項，可支援五個網站及選用的指標操作。請選擇官方 Apple 晶片版，ReflexLab 會將擴充功能註冊至獨立測試設定檔。",
    "5 サイトと任意のポインタ操作を使う場合に推奨します。公式の Apple シリコン版を選ぶと、専用のテストプロファイルに拡張機能が登録されます。",
    "Recomendado para los cinco sitios y el control del puntero. Elige la versión oficial para Apple Silicon. La extensión se registra en un perfil de prueba independiente.")
  static let downloadChrome = Phrase(
    "Get Chrome for Testing · Stable · mac-arm64",
    "下载 Chrome for Testing · Stable · mac-arm64",
    "取得 Chrome for Testing · 穩定版 · mac-arm64",
    "Chrome for Testing を入手 · 安定版 · mac-arm64",
    "Descargar Chrome for Testing · Estable · mac-arm64")
  static let moveChrome = Phrase(
    "Unzip the download and move the browser to Applications before choosing it here.",
    "解压下载文件，将浏览器移到「应用程序」后再选择。",
    "解壓縮後將瀏覽器移到「應用程式」，再於此處選取。",
    "展開したブラウザを「アプリケーション」に移してから選んでください。",
    "Descomprime el navegador y muévelo a Aplicaciones antes de seleccionarlo.")
  static let selectApp = Phrase(
    "Choose browser app…",
    "选择浏览器应用…",
    "選取瀏覽器應用程式…",
    "ブラウザを選択…",
    "Seleccionar navegador…")
  static let firstSearch = Phrase(
    "Use the task panel to try “Search Apple for iPhone”. A live search sends your query to the website. No paid model is used.",
    "打开操作面板试试「在苹果官网搜索 iPhone」。搜索词会发送到目标网站，不调用付费模型。",
    "在面板試試「在蘋果官網搜尋 iPhone」。查詢會送至該網站，無需付費模型。",
    "パネルで「AppleでiPhoneを検索」を試してください。検索語がサイトに送られます。有料モデルは使いません。",
    "Prueba «Busca iPhone en Apple» en el panel. Se envía la consulta al sitio sin usar modelos de pago.")
  static let apiURL = Phrase(
    "API URL ending in /v1 or ",
    "接口地址以 /v1 或以下路径结尾 ",
    "API 網址結尾為 /v1 或 ",
    "API URL の末尾は /v1 または ",
    "URL de API acabada en /v1 o ")
  static let modelID = Phrase("Model ID", "模型 ID", "模型 ID", "モデル ID", "ID de modelo")
  static let localHTTP = Phrase(
    "Local HTTP · No key",
    "本机 HTTP · 无需密钥",
    "本機 HTTP · 不使用金鑰",
    "ローカル HTTP · キー不要",
    "HTTP local · Sin clave")
  static let apiKey = Phrase("API key", "API 密钥", "API 金鑰", "API キー", "Clave API")
  static let mcpAuthorized = Phrase(
    "One MCP task authorized",
    "已授权一次 MCP 任务",
    "已授權一次 MCP 任務",
    "MCP タスクを 1 回許可しました",
    "Una tarea MCP autorizada")
  static let desktopAuthorized = Phrase(
    "One desktop task authorized",
    "已授权一次桌面任务",
    "已授權一次桌面任務",
    "デスクトップタスクを 1 回許可しました",
    "Una tarea del panel autorizada")
  static let onDemandHelp = Phrase(
    "On demand · Explicit steps run locally while the planner works.",
    "按需决策 · 本地执行明确步骤，规划模型同时工作。",
    "按需決策 · 規劃期間由本機執行明確步驟。",
    "必要時のみ判定 · 指定済みの手順は計画と並行してローカルで実行します。",
    "A demanda · Los pasos explícitos se ejecutan localmente durante la planificación.")
  static let everyStepHelp = Phrase(
    "Every step · Wait for a model decision before each action.",
    "逐步决策 · 每次操作前等待模型确认。",
    "每個步驟 · 每次操作前先等待模型決策。",
    "全ステップ · 毎回モデルの判定を待って操作します。",
    "Cada paso · Se espera la decisión del modelo antes de actuar.")
  static let mcpInstruction = Phrase(
    "Keep this app open. Ask Codex to call reflexlab_shop or reflexlab_drag with models set to live.",
    "请保持应用运行。让 Codex 调用 reflexlab_shop 或 reflexlab_drag，把 models 设为 live。",
    "請保持應用程式開啟。請 Codex 呼叫 reflexlab_shop 或 reflexlab_drag，將 models 設為 live。",
    "アプリを開いたまま、Codex に models を live にして reflexlab_shop または reflexlab_drag を呼ぶよう指示します。",
    "Deja la aplicación abierta. Pide a Codex que use reflexlab_shop o reflexlab_drag con models en live.")
  static let desktopInstruction = Phrase(
    "Open the task panel and run a supported search or prepared Finder drag.",
    "打开操作面板，运行支持的搜索或已准备的访达拖拽。",
    "請開啟操作面板，執行支援的搜尋或已準備的 Finder 拖曳。",
    "パネルを開き、対応する検索または準備済みの Finder ドラッグを実行してください。",
    "Abre el panel y ejecuta una búsqueda compatible o un arrastre preparado en Finder.")
  static let grantLifetime = Phrase(
    "The unused grant expires in five minutes. Revoking it or quitting the app removes access.",
    "授权未使用时五分钟失效，可随时撤销或退出应用。",
    "授權未使用時五分鐘後失效。撤銷授權或結束應用程式也會使授權失效。",
    "未使用の許可は 5 分で失効します。取り消しやアプリ終了でも失効します。",
    "El permiso sin usar caduca a los cinco minutos. También se anula al revocarlo o salir de la app.")
  static let revoke = Phrase("Revoke authorization", "撤销授权", "撤銷授權", "許可を取り消す", "Revocar permiso")
  static let chooseModels = Phrase("Choose your models", "选择模型", "選擇模型", "モデルを選択", "Elegir modelos")
  static let recommended = Phrase("Recommended", "推荐组合", "建議組合", "推奨", "Recomendado")
  static let useRecommended = Phrase(
    "Use recommended pair",
    "恢复推荐组合",
    "使用建議組合",
    "推奨の組み合わせを使う",
    "Usar combinación recomendada")
  static let useFor = Phrase("Use for", "使用场景", "用途", "用途", "Uso")
  static let practice = Phrase("Practice", "练习", "練習", "練習", "Práctica")
  static let nextDesktop = Phrase(
    "Next desktop task",
    "下一次桌面任务",
    "下一個桌面任務",
    "次のデスクトップ操作",
    "Próxima del panel")
  static let nextMCP = Phrase(
    "Next MCP task",
    "下一次 MCP 任务",
    "下一個 MCP 任務",
    "次の MCP タスク",
    "Próxima tarea MCP")
  static let mode = Phrase("Mode", "模式", "模式", "モード", "Modo")
  static let decisions = Phrase("Decisions", "决策方式", "決策", "判定", "Decisiones")
  static let everyStep = Phrase("Every step", "逐步决策", "每個步驟", "毎回", "Cada paso")
  static let planner = Phrase("Planner", "规划模型", "規劃模型", "計画モデル", "Planificador")
  static let deepSeekKey = Phrase(
    "DeepSeek API key", "DeepSeek API 密钥", "DeepSeek API 金鑰", "DeepSeek API キー", "Clave API de DeepSeek")
  static let qwenPlanKey = Phrase(
    "Qwen Token Plan API key", "千问 Token Plan API 密钥", "千問 Token Plan API 金鑰",
    "Qwen Token Plan API キー", "Clave API de Qwen Token Plan")
  static let qwenKey = Phrase(
    "Qwen API key", "千问 API 密钥", "千問 API 金鑰", "Qwen API キー", "Clave API de Qwen")
  static let customChat = Phrase("Custom chat", "自定义对话", "自訂對話模型", "カスタム", "Chat propio")
  static let decision = Phrase("Decision", "决策模型", "決策模型", "判定モデル", "Decisión")
  static let qwen = Phrase("Qwen", "千问", "千問", "Qwen", "Qwen")
  static let qwenAccount = Phrase("Qwen account", "千问账户", "千問帳戶", "Qwen アカウント", "Cuenta Qwen")
  static let studio = Phrase(
    "Model Studio · Beijing",
    "百炼 · 北京地域",
    "Model Studio · 北京",
    "Model Studio · 北京",
    "Model Studio · Pekín")
  static let workspace = Phrase(
    "Model Studio workspace ID",
    "百炼业务空间 ID",
    "Model Studio 工作區 ID",
    "Model Studio ワークスペース ID",
    "ID de espacio de Model Studio")
  static let sampleConsent = Phrase(
    "Sends only practice text and choices. Keys clear on submission or when you leave.",
    "仅发送练习文本和选项。提交或离开时清空密钥。",
    "僅傳送練習文字及選項。送出或離開時清除金鑰。",
    "練習用のテキストと選択肢のみを送信します。送信時と画面を離れる際にキーを消去します。",
    "Solo se envían texto y opciones de práctica. Las claves se borran al enviar o salir.")
  static let adaptiveHelp = Phrase(
    "Planning runs in parallel. Explicit steps run locally. The decision model checks inferred filters and result numbers.",
    "后台规划，本地执行明确步骤。未指定筛选项或结果序号时，才请决策模型确认。",
    "規劃在背景執行。本機處理明確步驟，決策模型檢查推斷出的篩選條件與結果序號。",
    "計画を並行処理し、明示された操作はローカルで実行します。推定した絞り込み条件と結果番号は判定モデルが確認します。",
    "El plan se calcula en paralelo. Los pasos explícitos son locales. El modelo valida filtros y posiciones inferidos.")
  static let liveConsent = Phrase(
    "Shares search terms, public labels or sample names. Keys stay in memory. Start within 5 min.",
    "会发送搜索词、公开标签或样本名。密钥仅存于内存，5 分钟内有效。",
    "會分享搜尋詞、公開標籤或範例檔名。金鑰僅存於記憶體。請於五分鐘內開始。",
    "検索語、公開ラベル、サンプル名を共有します。キーはメモリ内のみで使います。5 分以内に開始してください。",
    "Se comparten búsquedas, etiquetas públicas o nombres de muestra. Las claves quedan en memoria. Inicia en 5 min.")
  static let agree = Phrase(
    "I agree to 1 planning request and up to 3 decisions. Charges may apply.",
    "同意 1 次规划请求和最多 3 次决策请求，可能产生费用。",
    "我同意一次規劃和最多三次決策請求，可能產生費用。",
    "計画 1 回と判定最大 3 回のリクエストに同意します。料金が発生する場合があります。",
    "Acepto una solicitud de planificación y hasta tres decisiones. Pueden aplicarse cargos.")
  static let runOnce = Phrase(
    "Run once with my models",
    "用所选模型运行一次",
    "使用我的模型執行一次",
    "自分のモデルで 1 回実行",
    "Probar una vez con mis modelos")
  static let allowMCP = Phrase(
    "Authorize one MCP task",
    "授权一次 MCP 任务",
    "授權一次 MCP 任務",
    "MCP タスクを 1 回許可",
    "Autorizar una tarea MCP")
  static let allowDesktop = Phrase(
    "Authorize one desktop task",
    "授权一次桌面任务",
    "授權一次桌面任務",
    "デスクトップ操作を 1 回許可",
    "Autorizar una tarea del panel")
  static let connectCodex = Phrase("Connect Codex", "接入 Codex", "連接 Codex", "Codex を接続", "Conectar Codex")
  static let codexHelp = Phrase(
    "This adds a local MCP server named reflexlab-trial with your installed Codex CLI. Existing entries are kept. Start a fresh Codex session after connecting.",
    "使用已安装的 Codex CLI 添加本机 MCP 服务 reflexlab-trial。保留已有配置。连接后请新建 Codex 会话。",
    "使用已安裝的 Codex CLI 新增名為 reflexlab-trial 的本機 MCP 伺服器。保留現有設定。連接後請開啟新的 Codex 工作階段。",
    "インストール済みの Codex CLI でローカル MCP サーバー reflexlab-trial を追加します。既存設定は保持されます。接続後は新しい Codex セッションを開いてください。",
    "Usa tu CLI de Codex para añadir el servidor MCP local reflexlab-trial y conserva las entradas existentes. Abre una sesión nueva de Codex al terminar.")
  static let agentHelp = Phrase(
    "Agents can search or perform a prepared drag. A model-assisted task requires one-time authorization in Models. Agents cannot read keys or set endpoints.",
    "Agent 可以搜索或执行已准备的拖拽。使用模型须先在「模型」中单独授权一次。Agent 不能读取密钥或设置接口。",
    "代理程式可搜尋或執行已準備的拖曳。若要使用模型，請在「模型」內授權一次。代理程式無法讀取金鑰或更改端點。",
    "エージェントは検索や準備済みのドラッグを実行できます。モデルの利用には「モデル」で 1 回限りの許可が必要です。キーの読み取りや接続先の設定はできません。",
    "El agente puede buscar o ejecutar un arrastre preparado. El uso de modelos requiere un permiso de un solo uso en Modelos. El agente no puede leer claves ni cambiar las URL.")
  static let addCodex = Phrase("Add to Codex", "添加到 Codex", "新增至 Codex", "Codex に追加", "Añadir a Codex")
  static let stdioHelp = Phrase(
    "Other MCP clients can launch the same stdio executable without arguments. Keep the app in its installed location.",
    "其他 MCP 客户端可以无参数启动同一 stdio 程序。配置后请保留应用位置。",
    "其他 MCP 用戶端可以無參數啟動同一個 stdio 程式。請保留應用程式的安裝位置。",
    "他の MCP クライアントでも同じ stdio 実行ファイルを引数なしで使えます。アプリの場所は変更しないでください。",
    "Otros clientes MCP pueden iniciar el mismo ejecutable stdio sin argumentos. Mantén la app en su ubicación actual.")
  static let copyMCP = Phrase(
    "Copy MCP executable path",
    "复制 MCP 程序路径",
    "複製 MCP 執行檔路徑",
    "MCP 実行ファイルのパスをコピー",
    "Copiar ruta del ejecutable MCP")

  // Setup and engine status
  static let dedicatedDone = Phrase(
    "Chrome for Testing configured. Try the task panel.",
    "已配置独立浏览器，可以打开操作面板。",
    "已設定 Chrome for Testing。請試用操作面板。",
    "Chrome for Testing を設定しました。タスクパネルを試してください。",
    "Chrome for Testing configurado. Prueba el panel.")
  static let registered = Phrase(
    "Chrome host registered. Load the extension in Chrome.",
    "Chrome 通信程序已注册，请加载扩展。",
    "已註冊 Chrome 主機，請在 Chrome 載入擴充功能。",
    "Chrome ホストを登録しました。拡張機能を読み込んでください。",
    "Host de Chrome registrado. Carga la extensión en Chrome.")
  static let noBrowser = Phrase(
    "No browser connected yet.",
    "尚未配置浏览器。",
    "尚未連接瀏覽器。",
    "ブラウザは未接続です。",
    "No hay navegador conectado.")
  static let added = Phrase(
    "Added. Open a new Codex session.",
    "已添加，请新建 Codex 会话。",
    "已新增。請開啟新的 Codex 工作階段。",
    "追加しました。新しい Codex セッションを開いてください。",
    "Añadido. Abre una sesión nueva de Codex.")
  static let alreadyExists = Phrase(
    "This MCP name already exists. Nothing was changed.",
    "已有同名 MCP，未更改配置。",
    "MCP 名稱已存在，未變更設定。",
    "同じ MCP 名があるため変更しませんでした。",
    "Ya existe un MCP con ese nombre. No se hicieron cambios.")
  static let noCLI = Phrase(
    "Codex CLI not found. Use the executable path below.",
    "未找到 Codex CLI，可以复制程序路径。",
    "找不到 Codex CLI，請使用下方的執行檔路徑。",
    "Codex CLI が見つかりません。下の実行ファイルパスを使用してください。",
    "No se encontró la CLI de Codex. Usa la ruta indicada abajo.")
  static let browserBusy = Phrase(
    "Finish any task and quit the active browser before changing setup.",
    "请先结束任务，退出已连接的浏览器后再更改配置。",
    "變更設定前請先結束任務並退出使用中的瀏覽器。",
    "タスクと使用中のブラウザを終了してから設定を変更してください。",
    "Termina la tarea y cierra el navegador antes de cambiar la configuración.")
  static let tooLong = Phrase(
    "Check the length of your input.",
    "请检查输入长度。",
    "請檢查輸入長度。",
    "入力の長さを確認してください。",
    "Comprueba la longitud del texto.")
  static let hostConflict = Phrase(
    "An existing host uses a different app path. Nothing was overwritten.",
    "已有通信程序使用其他应用路径，未覆盖。",
    "現有主機使用不同的應用程式路徑，未覆寫設定。",
    "登録済みのホストは別のパスを使用しています。上書きしていません。",
    "El host existente usa otra ruta. No se sobrescribió.")
  static let moveFirst = Phrase(
    "Move the app to Applications, eject the disk image and reopen.",
    "请先将应用移到「应用程序」，推出映像后重新打开。",
    "請先將應用程式移至「應用程式」，退出磁碟映像檔後重新開啟。",
    "アプリを「アプリケーション」に移し、ディスクイメージを取り出してから開き直してください。",
    "Mueve la app a Aplicaciones, expulsa la imagen de disco y vuelve a abrirla.")
  static let badPlanner = Phrase(
    "Check the planner URL, model ID and key. No request was sent.",
    "请检查规划模型的地址、模型 ID 和密钥。尚未发送请求。",
    "請檢查規劃模型網址、ID 及金鑰。尚未送出請求。",
    "計画モデルの URL、ID、キーを確認してください。リクエストは未送信です。",
    "Revisa URL, ID y clave del planificador. No se ha enviado nada.")
  static let badDecision = Phrase(
    "Check the decision model, URL, workspace and key. No request was sent.",
    "请检查决策模型、接口地址、业务空间和密钥。尚未发送请求。",
    "請檢查決策模型、網址、工作區及金鑰。尚未送出請求。",
    "判定モデル、URL、ワークスペース、キーを確認してください。リクエストは未送信です。",
    "Revisa el modelo de decisión, la URL, el espacio y la clave. No se ha enviado nada.")
  static let cloudFailed = Phrase(
    "Sample stopped. Check model access, response format and keys. No automatic retry.",
    "示例已停止。请检查模型权限、返回格式和密钥。不会自动重试。",
    "練習已停止。請確認模型權限、回應格式及金鑰。不會自動重試。",
    "練習を停止しました。モデルの権限、応答形式とキーを確認してください。自動再試行はしません。",
    "Práctica detenida. Revisa el acceso, el formato de respuesta y las claves. No hay reintentos automáticos.")
  static let timedOut = Phrase(
    "Stopped after the time limit. No automatic retry.",
    "已超时停止，不会自动重试。",
    "逾時停止，不會自動重試。",
    "時間切れで停止しました。自動再試行はしません。",
    "Se agotó el tiempo. No hay reintentos automáticos.")
  static let choicesVerified = Phrase(
    "choices verified",
    "次选择正确",
    "個選項已驗證",
    "選択肢を検証済み",
    "opciones verificadas")
  static let setupFailed = Phrase(
    "Setup failed. Check the app location and try again.",
    "配置失败，请检查应用位置后重试。",
    "設定失敗，請檢查安裝位置後重試。",
    "設定に失敗しました。アプリの場所を確認して再試行してください。",
    "Falló la configuración. Revisa la ubicación y vuelve a intentarlo.")
  static let bundledUnavailable = Phrase(
    "Cannot start the bundled engine. Reinstall ReflexLab Trial.",
    "无法启动内置引擎，请重新安装试用版。",
    "無法啟動內建引擎，請重新安裝 ReflexLab Trial。",
    "内蔵エンジンを起動できません。ReflexLab Trial を再インストールしてください。",
    "No se pudo iniciar el motor. Reinstala ReflexLab Trial.")
  static let engineUnavailable = Phrase(
    "Desktop engine unavailable. Check the Python installation and reopen the app.",
    "无法连接本地引擎。请检查 Python 运行环境后重新打开应用。",
    "無法連接引擎。請檢查 Python 環境後重新開啟應用程式。",
    "エンジンを使用できません。Python の環境を確認してアプリを開き直してください。",
    "Motor no disponible. Comprueba Python y vuelve a abrir la app.")
  static let invalidReply = Phrase(
    "Invalid reply from the local engine.",
    "本地引擎返回了无效数据。",
    "本機引擎回應無效。",
    "ローカルエンジンの応答が無効です。",
    "La respuesta del motor local no es válida.")
  static let checkModels = Phrase(
    "Check both endpoints, model IDs and keys. No task was authorized.",
    "请检查两端地址、模型 ID 和密钥，本次未授权。",
    "請檢查兩個端點、模型 ID 及金鑰。此次未授權。",
    "両方の URL、モデル ID、キーを確認してください。許可されていません。",
    "Comprueba ambas URL, ID y claves. No se autorizó ninguna tarea.")
  static let checkPermissions = Phrase(
    "Check Accessibility, Input Monitoring and the two test windows.",
    "请检查辅助功能、输入监控权限和两个测试窗口。",
    "請檢查輔助使用、輸入監控權限及兩個測試視窗。",
    "アクセシビリティと入力監視の権限、両方のテストウィンドウを確認してください。",
    "Revisa Accesibilidad, Monitorización de entrada y las dos ventanas de prueba.")

  // Task guidance
  static let modelRejected = Phrase(
    "The model did not confirm the step. Check Models and authorize a new task.",
    "模型未能确认此步骤，已停止。请在「试用设置 → 模型」中检查配置并重新授权。",
    "模型未能確認此步驟，已停止。請在試用設定檢查模型並重新授權。",
    "モデルが手順を確認できないため停止しました。設定を確認し、もう一度許可してください。",
    "El modelo no confirmó el paso. Revisa Modelos y autoriza otra tarea.")
  static let chooseFirst = Phrase(
    "Choose a browser in Trial setup first.",
    "请先在试用设置中选择浏览器。",
    "請先在試用設定中選擇瀏覽器。",
    "初期設定でブラウザを選んでください。",
    "Elige un navegador en Configurar.")
  static let nativePermissions = Phrase(
    "Native input needs Accessibility and Input Monitoring.",
    "原生鼠标需要辅助功能与输入监控权限。",
    "原生滑鼠需要輔助使用與輸入監控權限。",
    "マウス操作にはアクセシビリティと入力監視の権限が必要です。",
    "El ratón requiere permisos de Accesibilidad y Monitorización de entrada.")
  static let macExtras = Phrase(
    "Install the mac extra in the browser environment.",
    "请在网页运行环境中安装 mac 依赖。",
    "請在網頁執行環境中安裝 mac 相依套件。",
    "ブラウザ環境に mac の追加パッケージをインストールしてください。",
    "Instala las dependencias mac en el entorno del navegador.")
  static let prepareFirst = Phrase(
    "Choose a speed and prepare a drag from More.",
    "请先选择原生鼠标速度，再从「更多」中准备 Finder 拖拽。",
    "請先選擇滑鼠速度，再從「更多」準備 Finder 拖曳。",
    "速度を選び、「その他」で Finder のドラッグを準備してください。",
    "Elige una velocidad y prepara el arrastre desde Más.")
  static let fileNames = Phrase(
    "Use one to three different prepared sample names.",
    "请使用本次准备的 1 到 3 个不同的文本文件名。",
    "請使用本次準備的一到三個不同文字檔名稱。",
    "準備したファイルから異なる名前を 1〜3 個指定してください。",
    "Usa entre uno y tres nombres de muestra distintos ya preparados.")
  static let useSpeed = Phrase(
    "Use the speed chosen during preparation.",
    "请选用准备工作区时的鼠标速度。",
    "請選用準備工作區時的滑鼠速度。",
    "準備時に選んだ速度を使用してください。",
    "Usa la velocidad elegida en la preparación.")
  static let dragInterrupted = Phrase(
    "Drag interrupted. The mouse has been released. Check the document before preparing again.",
    "拖拽被中断，已释放鼠标。请检查文稿后重新准备。",
    "拖曳中斷，已放開滑鼠。請檢查文件後重新準備。",
    "ドラッグが中断され、マウスボタンを離しました。書類を確認してから準備し直してください。",
    "Arrastre interrumpido. Se soltó el ratón. Revisa el documento y prepara otra vez.")
  static let catalogOnly = Phrase(
    "Choose a named catalog example for native clicks.",
    "原生鼠标支持按名称打开的目录任务，请选择网站示例。",
    "原生點擊適用於按名稱開啟的目錄任務，請選擇網站範例。",
    "マウス操作には商品名を指定するカタログ例を選んでください。",
    "Para usar el ratón, elige un ejemplo de catálogo con un título concreto.")
  static let dragHelp = Phrase(
    "Use More to prepare a drag, then enter the sample file names.",
    "请从「更多」菜单准备拖拽，然后按示例填写文件名。",
    "請從「更多」準備拖曳，再依範例填入檔案名稱。",
    "「その他」でドラッグを準備し、例に従ってファイル名を入力してください。",
    "Prepara un arrastre desde Más y escribe los nombres de archivo del ejemplo.")
  static let catalogHelp = Phrase(
    "Specify a site, query, filter and full title. See More for examples.",
    "请指定网站、搜索词、筛选项和完整标题。可在「更多」菜单选择示例。",
    "請指定網站、搜尋詞、篩選項及完整標題。可從「更多」選取範例。",
    "サイト、検索語、絞り込み条件、完全なタイトルを指定してください。「その他」に例があります。",
    "Indica sitio, búsqueda, filtro y título completo. Consulta los ejemplos en Más.")
  static let catalogBrowser = Phrase(
    "Check the dedicated browser and Playwright runtime.",
    "请检查独立测试浏览器和 Playwright 运行环境。",
    "請檢查獨立測試瀏覽器及 Playwright 環境。",
    "専用ブラウザと Playwright の環境を確認してください。",
    "Comprueba el navegador de prueba y el entorno de Playwright.")
  static let ambiguous = Phrase(
    "Check the page, filter and result name. The target is ambiguous.",
    "未能唯一确认网页上的目标。请检查测试页面、筛选条件和目标名称。",
    "無法唯一確認目標。請檢查頁面、篩選條件及名稱。",
    "対象を一意に特定できません。ページ、条件、名前を確認してください。",
    "No se pudo identificar un único resultado. Revisa la página, el filtro y el título.")
  static let shoppingHelp = Phrase(
    "Specify a store, query and action. Try an example in the task panel.",
    "请指定店铺、关键词和操作。例如「在三民书局搜索 Python，筛选繁体书，打开第二本」。",
    "請指定商店、關鍵字及操作，例如「在三民書局搜尋 Python，篩選繁體書，打開第二本」。",
    "お店、検索語、操作を指定してください。例「AppleでiPhoneを検索」",
    "Indica tienda, búsqueda y acción. Prueba «Busca iPhone en Apple».")
  static let pageTimeout = Phrase(
    "The page or extension timed out. Check the Chrome tab.",
    "网页或扩展响应超时。请检查 Chrome 中的任务标签页，再重新运行。",
    "網頁或擴充功能逾時。請檢查 Chrome 的任務分頁。",
    "ページか拡張機能がタイムアウトしました。Chrome のタブを確認してください。",
    "Se agotó el tiempo. Comprueba la pestaña de Chrome.")
  static let firstTen = Phrase(
    "Select one of the first 10 results.",
    "请在前 10 个搜索结果中选择一项。",
    "請選擇前 10 個搜尋結果中的一項。",
    "先頭の 10 件から選んでください。",
    "Elige uno de los 10 primeros resultados.")
  static let unsupportedStore = Phrase(
    "Choose a supported site from the examples.",
    "暂不支持该网站。请从示例中选择支持的网站。",
    "請從範例選擇支援的網站。",
    "例から対応サイトを選んでください。",
    "Elige un sitio admitido de los ejemplos.")
  static let readOnlyHelp = Phrase(
    "Only searches, category filters and detail pages are supported.",
    "仅支持搜索、分类筛选和查看详情。无法购买、登录或提交信息。",
    "僅支援搜尋、分類篩選和檢視詳情。無法購買、登入或提交資料。",
    "検索、絞り込み、詳細表示のみ可能です。購入、ログイン、送信はできません。",
    "Solo búsqueda, filtro y detalles. No se admiten compras, inicios de sesión ni envíos.")
  static let filterHelp = Phrase(
    "Select Accessories at Apple or a book category at Sanmin.",
    "筛选条件不可用。Apple 支持配件，三民书局支持繁体书、简体书和外文书。",
    "無法使用該篩選條件。Apple 支援配件，三民書局支援繁體書、簡體書和外文書。",
    "Apple はアクセサリ、三民書局は繁体字、簡体字、洋書から選んでください。",
    "En Apple elige accesorios. En Sanmin elige libros en chino tradicional, simplificado u otros idiomas.")
  static let tooFew = Phrase(
    "Choose an earlier result. There are too few matches.",
    "符合条件的商品不足，请选择更靠前的结果。",
    "符合條件的結果不足，請選擇較前面的項目。",
    "該当件数が足りません。もっと前の結果を選んでください。",
    "No hay suficientes resultados. Elige una posición anterior.")
  static let noExtension = Phrase(
    "Open Chrome and enable the ReflexLab extension.",
    "未连接扩展。请打开 Chrome，确认已启用 ReflexLab 扩展后重试。",
    "尚未連接擴充功能。請開啟 Chrome 並啟用 ReflexLab 擴充功能。",
    "Chrome を開き、ReflexLab 拡張機能を有効にしてください。",
    "Abre Chrome y activa la extensión de ReflexLab.")
  static let changedPage = Phrase(
    "The page or product changed. Check Chrome before trying again.",
    "任务页面或选中商品已变化。请检查 Chrome 后重新运行。",
    "任務頁面或商品已變更。請檢查 Chrome 後重試。",
    "ページか商品が変わりました。Chrome を確認してから再実行してください。",
    "Cambió la página o el producto. Revisa Chrome antes de repetir.")
  static let chromeLost = Phrase(
    "Chrome disconnected. Check the tab before trying again.",
    "Chrome 连接已中断。请检查任务标签页后重新运行。",
    "Chrome 已中斷連線。請檢查分頁後重試。",
    "Chrome の接続が切れました。タブを確認してから再実行してください。",
    "Se desconectó Chrome. Comprueba la pestaña antes de repetir.")

  // Language and counts
  static let languageLabel = Phrase("Language", "语言", "語言", "言語", "Idioma")
  static let oneTask = Phrase("task", "个任务", "個任務", "タスク", "tarea")
  static let manyTasks = Phrase("tasks", "个任务", "個任務", "タスク", "tareas")
}
