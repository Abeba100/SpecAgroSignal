$ErrorActionPreference = 'Stop'

$projectRoot = Split-Path -Parent $PSScriptRoot
$outputPath = Join-Path $projectRoot 'Инструкция_подключения_СпецАгроСигнал_v1.1.docx'
$pinoutImage = Join-Path $projectRoot 'waveshare-esp32-one-pinout-clean.png'

$wdCollapseEnd = 0
$wdPageBreak = 7
$wdAlignLeft = 0
$wdAlignCenter = 1
$wdAlignRight = 2
$wdCellAlignVerticalCenter = 1
$wdPreferredWidthPoints = 3
$wdBorderTop = -1
$wdBorderLeft = -2
$wdBorderBottom = -3
$wdBorderRight = -4
$wdBorderHorizontal = -5
$wdBorderVertical = -6
$wdLineStyleSingle = 1
$wdFieldPage = 33
$wdFieldNumPages = 26
$wdFormatDocumentDefault = 16
$wdStyleNormal = -1
$wdStyleHeading1 = -2
$wdStyleHeading2 = -3
$wdStyleHeading3 = -4
$msoTrue = -1
$msoFalse = 0

$blue = 0xB5742E
$darkBlue = 0x784D1F
$navy = 0x3B2A18
$lightBlue = 0xF5EEE8
$lightGray = 0xF3F3F3
$midGray = 0xD9D9D9
$darkGray = 0x555555
$white = 0xFFFFFF
$amber = 0xD9EAFB
$redFill = 0xE7E6FF
$greenFill = 0xE9F2E2

function InchesToPoints([double]$inches) { return $inches * 72.0 }

$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0
Write-Output 'Word started'

try {
    $doc = $word.Documents.Add()
    $doc.PageSetup.PaperSize = 2 # Letter
    $doc.PageSetup.Orientation = 0
    $doc.PageSetup.TopMargin = InchesToPoints 1.0
    $doc.PageSetup.BottomMargin = InchesToPoints 1.0
    $doc.PageSetup.LeftMargin = InchesToPoints 1.0
    $doc.PageSetup.RightMargin = InchesToPoints 1.0
    $doc.PageSetup.HeaderDistance = InchesToPoints 0.49
    $doc.PageSetup.FooterDistance = InchesToPoints 0.49

    $normal = $doc.Styles.Item($wdStyleNormal)
    $normal.Font.Name = 'Calibri'
    $normal.Font.Size = 11
    $normal.ParagraphFormat.SpaceAfter = 6
    $normal.ParagraphFormat.LineSpacingRule = 5
    $normal.ParagraphFormat.LineSpacing = 14

    $h1 = $doc.Styles.Item($wdStyleHeading1)
    $h1.Font.Name = 'Calibri'
    $h1.Font.Size = 16
    $h1.Font.Bold = $true
    $h1.Font.Color = $blue
    $h1.ParagraphFormat.SpaceBefore = 18
    $h1.ParagraphFormat.SpaceAfter = 10
    $h1.ParagraphFormat.KeepWithNext = $true

    $h2 = $doc.Styles.Item($wdStyleHeading2)
    $h2.Font.Name = 'Calibri'
    $h2.Font.Size = 13
    $h2.Font.Bold = $true
    $h2.Font.Color = $blue
    $h2.ParagraphFormat.SpaceBefore = 14
    $h2.ParagraphFormat.SpaceAfter = 7
    $h2.ParagraphFormat.KeepWithNext = $true

    $h3 = $doc.Styles.Item($wdStyleHeading3)
    $h3.Font.Name = 'Calibri'
    $h3.Font.Size = 12
    $h3.Font.Bold = $true
    $h3.Font.Color = $darkBlue
    $h3.ParagraphFormat.SpaceBefore = 10
    $h3.ParagraphFormat.SpaceAfter = 5
    $h3.ParagraphFormat.KeepWithNext = $true

    $doc.Sections.Item(1).PageSetup.DifferentFirstPageHeaderFooter = $true
    $header = $doc.Sections.Item(1).Headers.Item(1).Range
    $header.Text = 'СПЕЦАГРОСИГНАЛ  •  ПОДКЛЮЧЕНИЕ ПЕРВОГО СТЕНДА'
    $header.Font.Name = 'Calibri'
    $header.Font.Size = 8
    $header.Font.Color = $darkGray
    $header.ParagraphFormat.Alignment = $wdAlignRight

    $footer = $doc.Sections.Item(1).Footers.Item(1).Range
    $footer.Text = ''
    $footerTable = $doc.Tables.Add($footer, 1, 2)
    $footerTable.AllowAutoFit = $false
    $footerTable.PreferredWidthType = $wdPreferredWidthPoints
    $footerTable.PreferredWidth = InchesToPoints 6.5
    $footerTable.Columns.Item(1).PreferredWidth = InchesToPoints 3.25
    $footerTable.Columns.Item(2).PreferredWidth = InchesToPoints 3.25
    $footerTable.Borders.Enable = 0
    $footerTable.Cell(1,1).Range.Text = 'Версия 1.1  •  02.09.2026'
    $footerTable.Cell(1,2).Range.Text = 'Страница '
    $footerTable.Cell(1,1).Range.Font.Name = 'Calibri'
    $footerTable.Cell(1,2).Range.Font.Name = 'Calibri'
    $footerTable.Cell(1,1).Range.Font.Size = 8
    $footerTable.Cell(1,2).Range.Font.Size = 8
    $footerTable.Cell(1,1).Range.Font.Color = $darkGray
    $footerTable.Cell(1,2).Range.Font.Color = $darkGray
    $footerTable.Cell(1,2).Range.ParagraphFormat.Alignment = $wdAlignRight
    $pageRange = $footerTable.Cell(1,2).Range
    $pageRange.End = $pageRange.End - 1
    $pageRange.Collapse($wdCollapseEnd)
    [void]$doc.Fields.Add($pageRange, $wdFieldPage)
    Write-Output 'Styles and headers ready'

    function New-EndRange {
        for ($attempt = 1; $attempt -le 20; $attempt++) {
            try {
                return $doc.Range($doc.Content.End - 1, $doc.Content.End - 1)
            }
            catch {
                if ($attempt -eq 20) { throw }
                Start-Sleep -Milliseconds 200
            }
        }
    }

    function Add-Para {
        param(
            [string]$Text = '',
            [string]$Style = 'Normal',
            [int]$Align = 0,
            [bool]$Bold = $false,
            [double]$Size = 0,
            [int]$Color = -1,
            [double]$Before = -1,
            [double]$After = -1,
            [bool]$Keep = $false
        )
        $r = New-EndRange
        $r.InsertAfter($Text)
        $r.InsertParagraphAfter()
        $p = $doc.Paragraphs.Item($doc.Paragraphs.Count - 1)
        if ($Style) {
            $styleId = switch ($Style) {
                'Heading 1' { $wdStyleHeading1 }
                'Heading 2' { $wdStyleHeading2 }
                'Heading 3' { $wdStyleHeading3 }
                default { $wdStyleNormal }
            }
            $p.Range.Style = $styleId
        }
        $p.Alignment = $Align
        if ($Bold) { $p.Range.Font.Bold = $true }
        if ($Size -gt 0) { $p.Range.Font.Size = $Size }
        if ($Color -ge 0) { $p.Range.Font.Color = $Color }
        if ($Before -ge 0) { $p.SpaceBefore = $Before }
        if ($After -ge 0) { $p.SpaceAfter = $After }
        if ($Keep) { $p.KeepWithNext = $true }
        return $p
    }

    function Add-PageBreak {
        $r = New-EndRange
        $r.InsertBreak($wdPageBreak)
    }

    function Add-Bullets {
        param([string[]]$Items)
        foreach ($item in $Items) {
            $p = Add-Para -Text $item -After 4
            $p.LeftIndent = InchesToPoints 0.375
            $p.FirstLineIndent = -(InchesToPoints 0.188)
            $p.Range.ListFormat.ApplyBulletDefault()
        }
    }

    function Add-Steps {
        param([string[]]$Items)
        foreach ($item in $Items) {
            $p = Add-Para -Text $item -After 5
            $p.LeftIndent = InchesToPoints 0.375
            $p.FirstLineIndent = -(InchesToPoints 0.188)
            $p.Range.ListFormat.ApplyNumberDefault()
        }
    }

    function Add-Callout {
        param(
            [string]$Title,
            [string]$Body,
            [int]$Fill = 0xF5EEE8,
            [int]$Border = 0xB5742E
        )
        $r = New-EndRange
        $t = $doc.Tables.Add($r, 1, 1)
        $t.AllowAutoFit = $false
        $t.PreferredWidthType = $wdPreferredWidthPoints
        $t.PreferredWidth = InchesToPoints 6.5
        $t.LeftPadding = 8
        $t.RightPadding = 8
        $t.TopPadding = 6
        $t.BottomPadding = 6
        $t.Cell(1,1).Shading.BackgroundPatternColor = $Fill
        foreach ($b in @($wdBorderTop,$wdBorderLeft,$wdBorderBottom,$wdBorderRight)) {
            $t.Borders.Item($b).LineStyle = $wdLineStyleSingle
            $t.Borders.Item($b).Color = $Border
            $t.Borders.Item($b).LineWidth = 8
        }
        $cell = $t.Cell(1,1).Range
        $cell.Text = "$Title`r$Body"
        $cell.Font.Name = 'Calibri'
        $cell.Font.Size = 10.5
        $cell.Paragraphs.Item(1).Range.Font.Bold = $true
        $cell.Paragraphs.Item(1).Range.Font.Color = $darkBlue
        $cell.Paragraphs.Item(1).SpaceAfter = 3
        $cell.Paragraphs.Item(2).SpaceAfter = 0
        [void](Add-Para -Text '' -After 2)
    }

    function Add-Table {
        param(
            [string[]]$Headers,
            [object[]]$Rows,
            [double[]]$Widths
        )
        $r = New-EndRange
        $t = $doc.Tables.Add($r, $Rows.Count + 1, $Headers.Count)
        $t.AllowAutoFit = $false
        $t.PreferredWidthType = $wdPreferredWidthPoints
        $t.PreferredWidth = InchesToPoints 6.5
        $t.LeftPadding = 6
        $t.RightPadding = 6
        $t.TopPadding = 4
        $t.BottomPadding = 4
        $t.Rows.Item(1).HeadingFormat = $true
        for ($c = 1; $c -le $Headers.Count; $c++) {
            $t.Cell(1,$c).Range.Text = $Headers[$c-1]
            $t.Cell(1,$c).Range.Font.Bold = $true
            $t.Cell(1,$c).Range.Font.Color = $navy
            $t.Cell(1,$c).Shading.BackgroundPatternColor = $lightBlue
            $t.Cell(1,$c).VerticalAlignment = $wdCellAlignVerticalCenter
            if ($Widths.Count -ge $c) { $t.Columns.Item($c).PreferredWidth = InchesToPoints $Widths[$c-1] }
        }
        for ($i = 0; $i -lt $Rows.Count; $i++) {
            for ($c = 0; $c -lt $Headers.Count; $c++) {
                $value = if ($c -lt $Rows[$i].Count) { [string]$Rows[$i][$c] } else { '' }
                $t.Cell($i+2,$c+1).Range.Text = $value
                $t.Cell($i+2,$c+1).Range.Font.Name = 'Calibri'
                $t.Cell($i+2,$c+1).Range.Font.Size = 9.4
                $t.Cell($i+2,$c+1).VerticalAlignment = $wdCellAlignVerticalCenter
            }
        }
        foreach ($b in @($wdBorderTop,$wdBorderLeft,$wdBorderBottom,$wdBorderRight,$wdBorderHorizontal,$wdBorderVertical)) {
            $t.Borders.Item($b).LineStyle = $wdLineStyleSingle
            $t.Borders.Item($b).Color = $midGray
            $t.Borders.Item($b).LineWidth = 4
        }
        [void](Add-Para -Text '' -After 2)
        return $t
    }

    function Add-CodeBlock {
        param([string]$Code)
        $r = New-EndRange
        $t = $doc.Tables.Add($r, 1, 1)
        $t.AllowAutoFit = $false
        $t.PreferredWidthType = $wdPreferredWidthPoints
        $t.PreferredWidth = InchesToPoints 6.5
        $t.LeftPadding = 8
        $t.RightPadding = 8
        $t.TopPadding = 6
        $t.BottomPadding = 6
        $t.Cell(1,1).Shading.BackgroundPatternColor = $lightGray
        $t.Cell(1,1).Range.Text = $Code
        $t.Cell(1,1).Range.Font.Name = 'Consolas'
        $t.Cell(1,1).Range.Font.Size = 8.5
        foreach ($b in @($wdBorderTop,$wdBorderLeft,$wdBorderBottom,$wdBorderRight)) {
            $t.Borders.Item($b).LineStyle = $wdLineStyleSingle
            $t.Borders.Item($b).Color = $midGray
            $t.Borders.Item($b).LineWidth = 4
        }
        [void](Add-Para -Text '' -After 2)
    }

    function Add-LinkLine {
        param([string]$Label, [string]$Url)
        $p = Add-Para -Text $Label -After 4
        $r = $p.Range
        $r.End = $r.End - 1
        [void]$doc.Hyperlinks.Add($r, $Url)
    }

    # Cover
    Write-Output 'Writing cover'
    $bar = Add-Para -Text 'ПЕРВЫЙ РЕАЛЬНЫЙ СТЕНД' -Bold $true -Size 10 -Color $white -After 28
    $bar.Shading.BackgroundPatternColor = $blue
    $bar.LeftIndent = 8
    $bar.RightIndent = 8
    $bar.SpaceBefore = 8
    $bar.SpaceAfter = 28

    [void](Add-Para -Text 'Инструкция по подключению оборудования' -Bold $true -Size 27 -Color $navy -After 9)
    [void](Add-Para -Text 'Датчики → Waveshare ESP32 One → Wi‑Fi/MQTT → приложение → предупреждение' -Size 14 -Color $blue -After 22)
    [void](Add-Para -Text 'СпецАгроСигнал' -Bold $true -Size 18 -Color $darkBlue -After 5)
    [void](Add-Para -Text 'Версия 1.1 • 2 сентября 2026' -Size 10 -Color $darkGray -After 28)

    Add-Callout -Title 'Главное правило' -Body 'Сначала полностью соберите и проверьте низковольтную часть 3,3/5/12 В. Подключение блока Mean Well NPF‑40‑12 к сети 230 В должен выполнить квалифицированный электрик в закрытой коробке с предохранителем и разгрузкой кабеля.' -Fill $redFill -Border 0x5050C0

    [void](Add-Para -Text 'Инструкция рассчитана на комплект:' -Bold $true -Size 11 -After 6)
    Add-Bullets @(
        '2 × Waveshare ESP32 One; 2 × Sensirion SCD30; 2 × Sensirion SHT85;',
        '1 × Winsen ZE03‑NH3; 1 × INA219; 1 × вентилятор 12 В;',
        '1 × MOSFET‑модуль LR7843; 1 × Mean Well NPF‑40‑12;',
        'корпуса, гермовводы, клеммы и кабель; PN532/NFC и USB–RS485 — отдельный второй этап.'
    )
    [void](Add-Para -Text 'Если маркировка на вашей плате отличается хотя бы на один символ — не подавайте питание: сначала сфотографируйте обе стороны платы и разъёмы.' -Bold $true -Color $darkBlue -Before 14 -After 0)

    Add-PageBreak
    Write-Output 'Cover ready'

    # Quick start / contents
    [void](Add-Para -Text 'Как пользоваться инструкцией' -Style 'Heading 1')
    Add-Callout -Title 'Рекомендуемый маршрут' -Body '1) проверьте комплект и распиновку; 2) соберите узел №2 без силовой части; 3) повторите I²C‑часть на узле №1; 4) подключите ZE03; 5) только затем добавьте 12‑вольтовый вентилятор; 6) прошейте и проверьте MQTT.' -Fill $greenFill -Border 0x579B45

    [void](Add-Para -Text 'Содержание' -Style 'Heading 2')
    $tocRange = New-EndRange
    [void]$doc.TablesOfContents.Add($tocRange, $true, 1, 3)
    [void](Add-Para -Text '' -After 2)

    [void](Add-Para -Text 'Что получится в конце' -Style 'Heading 2')
    Add-Bullets @(
        'Узел №1 измеряет температуру, влажность, CO₂, NH₃ и ток вентилятора.',
        'Узел №2 измеряет температуру, влажность и CO₂ во второй зоне.',
        'Оба ESP32 отправляют пакеты прямо на локальный MQTT‑брокер компьютера по Wi‑Fi 2,4 ГГц.',
        'FastAPI сохраняет данные в PostgreSQL, приложение показывает статус и создаёт предупреждения.'
    )

    Add-Callout -Title 'Важное ограничение' -Body 'Это пилотная система мониторинга, а не сертифицированная аварийная защита. Для охраны жизни людей и животных NH₃ должен контролироваться поверенным промышленным газоанализатором и действующими процедурами безопасности.' -Fill $amber -Border 0x1B7CC1

    Add-PageBreak

    # Corrections
    Write-Output 'Writing sections 1-6'
    [void](Add-Para -Text '1. Три обязательные проверки до сборки' -Style 'Heading 1')
    [void](Add-Para -Text 'Купленная плата Waveshare ESP32 One имеет 40‑контактный разъём, похожий на Raspberry Pi, но его GPIO отличаются от обычного ESP32 DevKit. Поэтому прежняя типовая распиновка для DevKit к этой плате не подходит.' -After 8)

    $rows = @(
        @('I²C', 'До версии 1.1: GPIO 21/22', 'Исправлено: GPIO 18/23, физические контакты 3/5'),
        @('ZE03 UART', 'До версии 1.1: GPIO 16/17', 'Исправлено: RX GPIO19 (контакт 11), TX GPIO25 (контакт 40)'),
        @('ZE03 кадр', 'До версии 1.1: 0x17 и байты 4–5', 'Исправлено: 0x86, данные 2–3, газ NH₃ = 0x02')
    )
    [void](Add-Table -Headers @('Узел','Неверно для этой платы','Правильно') -Rows $rows -Widths @(1.05,2.25,3.20))

    Add-Callout -Title 'Стоп‑условие' -Body 'Ниже физические номера контактов относятся только к Waveshare ESP32 One. Если у вас ESP32‑DevKitC‑32D или другая плата, эту таблицу не используйте — пришлите фото платы, и распиновка будет другой.' -Fill $redFill -Border 0x5050C0

    [void](Add-Para -Text 'Что ещё нужно иметь под рукой' -Style 'Heading 2')
    Add-Bullets @(
        'мультиметр с режимами постоянного напряжения и прозвонки;',
        'держатель предохранителя и предохранитель 1 А в 12‑вольтовую ветвь вентилятора;',
        'две макетные платы 7×9 см, Dupont мама–мама и папа–мама, два USB‑кабеля с передачей данных;',
        'резисторы 4,7 кОм, два диода 1N4001 и термоусадочные соединители;',
        'отвёртка, бокорезы, паяльник, стяжки и средство нагрева термоусадки;',
        'для 230 В — сертифицированный сетевой шнур 250 В, ввод с разгрузкой и закрытая распредкоробка; монтаж выполняет электрик.'
    )
    [void](Add-Para -Text 'Купленный силиконовый кабель 3×0,5 мм² используйте на стороне 12 В. Не применяйте его для сети 230 В, пока на самом кабеле и в паспорте не подтверждено соответствующее напряжение и назначение.' -Bold $true -After 6)

    [void](Add-Para -Text 'Проверенная докупка на «Амперкот»' -Style 'Heading 2')
    $rows = @(
        @('Мультиметр Victor VC890C+', '1', '3 020 ₽'),
        @('Держатель 5×20 мм + предохранители 1 А', '1 + 3', '27 ₽'),
        @('Макетная плата 7×9 см', '2', '130 ₽'),
        @('Dupont мама–мама + папа–мама', '2 набора', '180 ₽'),
        @('Резисторы 4,7 кОм, 10 шт.', '1 набор', '20 ₽'),
        @('USB A–microUSB с данными', '2', '90 ₽'),
        @('Диод 1N4001', '2', '6 ₽'),
        @('Термоусадочные соединители с припоем', '1 набор', '455 ₽')
    )
    [void](Add-Table -Headers @('Позиция','Количество','Сумма') -Rows $rows -Widths @(4.10,1.05,1.35))
    Add-Callout -Title 'Итого докупка' -Body '3 928 ₽ без доставки. Все низковольтные позиции проверены в московском наличии 2 сентября 2026 года. Сетевые детали 230 В в корзину не добавлены: их выбирает электрик под место монтажа.' -Fill $greenFill -Border 0x579B45

    Add-PageBreak

    # Pinout
    [void](Add-Para -Text '2. Ориентация и распиновка Waveshare ESP32 One' -Style 'Heading 1')
    [void](Add-Para -Text 'Держите плату USB‑разъёмом вниз, как на рисунке. Нечётные физические контакты находятся слева, чётные — справа. Перед вставкой каждого провода дважды проверьте именно физический номер и надпись GPIO.' -After 8)
    if (Test-Path $pinoutImage) {
        $r = New-EndRange
        $shape = $doc.InlineShapes.AddPicture($pinoutImage, $false, $true, $r)
        $shape.LockAspectRatio = $msoTrue
        $shape.Width = InchesToPoints 5.5
        $shape.Range.ParagraphFormat.Alignment = $wdAlignCenter
        $afterPicture = New-EndRange
        $afterPicture.InsertParagraphAfter()
        [void](Add-Para -Text 'Рисунок 1. Распиновка Waveshare ESP32 One; сверена с официальной электрической схемой Waveshare.' -Align $wdAlignCenter -Size 8.5 -Color $darkGray -After 8)
    }

    $rows = @(
        @('1', '3V3', 'Питание 3,3 В для SHT85, INA219, PN532'),
        @('2 или 4', '5V', 'Питание SCD30 и ZE03; сначала измерить напряжение'),
        @('3', 'GPIO18 / SDA', 'Общая линия I²C SDA'),
        @('5', 'GPIO23 / SCL', 'Общая линия I²C SCL'),
        @('6, 9, 14, 20, 25, 30, 34, 39', 'GND', 'Общая низковольтная земля'),
        @('11', 'GPIO19', 'Приём ESP32: подключить TXD датчика ZE03'),
        @('18', 'GPIO4', 'IRQ для PN532 — только второй этап'),
        @('23', 'GPIO14', 'Управление PWM/S MOSFET — стендовый вентилятор'),
        @('24', 'GPIO5', 'RESET для PN532 — только второй этап'),
        @('40', 'GPIO25', 'Передача ESP32: RXD ZE03, необязательно в активном режиме')
    )
    [void](Add-Table -Headers @('Физ. контакт','Сигнал','Использование') -Rows $rows -Widths @(1.25,1.55,3.70))
    Add-Callout -Title 'Не путайте' -Body 'Контакт 33 — это GPIO21 и встроенный LED, а контакт 26 — GPIO22/CS1. Для I²C на этой плате используются физические контакты 3 и 5, то есть GPIO18 и GPIO23.' -Fill $amber -Border 0x1B7CC1

    # Node plan
    [void](Add-Para -Text '3. Как разделить оборудование на два узла' -Style 'Heading 1')
    $rows = @(
        @('Узел №1 — основная зона', 'ESP32 One №1; SHT85 №1; SCD30 №1; ZE03‑NH3; INA219; LR7843; вентилятор 12 В', 'Полный контроль микроклимата и проверка вентилятора'),
        @('Узел №2 — вторая зона', 'ESP32 One №2; SHT85 №2; SCD30 №2', 'Температура, влажность и CO₂'),
        @('Компьютер‑шлюз', 'Windows‑ПК с Docker, Mosquitto, FastAPI, PostgreSQL и приложением', 'На первом MVP отдельный Raspberry Pi не нужен'),
        @('Позже', 'PN532/NFC и USB–RS485', 'Пропуска сотрудников и будущие промышленные Modbus‑датчики')
    )
    [void](Add-Table -Headers @('Часть','Что входит','Назначение') -Rows $rows -Widths @(1.45,3.25,1.80))

    [void](Add-Para -Text 'Логика всей системы' -Style 'Heading 2')
    $rows = @(
        @('Датчики', 'SHT85 + SCD30 + ZE03 + INA219'),
        @('Контроллер', 'Waveshare ESP32 One читает I²C/UART и формирует подписанный пакет'),
        @('Локальная сеть', 'ESP32 → Wi‑Fi 2,4 ГГц → MQTT на компьютере'),
        @('Сервер', 'Mosquitto → FastAPI → PostgreSQL'),
        @('Пользователь', 'Приложение показывает данные и создаёт предупреждение при отклонении')
    )
    [void](Add-Table -Headers @('Этап','Что происходит') -Rows $rows -Widths @(1.35,5.15))

    Add-Callout -Title 'Почему начинаем с узла №2' -Body 'В нём нет газового датчика и силовой цепи 12 В. На нём проще безопасно проверить питание, I²C, прошивку, Wi‑Fi и MQTT. После успеха та же I²C‑часть переносится на узел №1.' -Fill $greenFill -Border 0x579B45

    Add-PageBreak

    # Node 2 wiring
    [void](Add-Para -Text '4. Сборка узла №2: SHT85 + SCD30' -Style 'Heading 1')
    [void](Add-Para -Text 'Питание должно быть отключено. Сначала соедините только провода; USB подключайте после прозвонки.' -Bold $true -After 8)

    $rows = @(
        @('SHT85 VDD (контакт 2 датчика)', 'ESP32 физ. 1', '3,3 В'),
        @('SHT85 VSS/GND (контакт 3)', 'ESP32 физ. 6', 'GND'),
        @('SHT85 SDA (контакт 4)', 'ESP32 физ. 3', 'GPIO18 / SDA'),
        @('SHT85 SCL (контакт 1)', 'ESP32 физ. 5', 'GPIO23 / SCL'),
        @('SCD30 VDD', 'ESP32 физ. 2', '5 В'),
        @('SCD30 GND', 'ESP32 физ. 6', 'GND'),
        @('SCD30 RX/SDA', 'ESP32 физ. 3', 'GPIO18 / SDA'),
        @('SCD30 TX/SCL', 'ESP32 физ. 5', 'GPIO23 / SCL'),
        @('SCD30 SEL', 'не подключать или GND', 'Режим I²C'),
        @('SCD30 RDY и PWM', 'не подключать', 'В этом проекте не используются')
    )
    [void](Add-Table -Headers @('Контакт датчика','Куда подключить','Что это') -Rows $rows -Widths @(2.25,1.75,2.50))

    Add-Callout -Title 'SHT85: смотрим сверху' -Body 'По официальной схеме SHT85 при взгляде сверху контакты: 1 = SCL, 2 = VDD, 3 = VSS/GND, 4 = SDA. Если у вас готовая плата‑переходник с подписями, ориентируйтесь на подписи платы, а не на положение ножек.' -Fill $lightBlue -Border $blue
    Add-Callout -Title 'Резисторы I²C' -Body 'Сначала осмотрите готовые платы: если на них уже стоят подтяжки SDA/SCL к 3,3 В, дополнительные резисторы не ставьте. Если подтяжек нет или шина нестабильна, на каждом узле поставьте по одному 4,7 кОм от SDA к 3,3 В и от SCL к 3,3 В.' -Fill $lightBlue -Border $blue

    [void](Add-Para -Text 'Порядок проверки' -Style 'Heading 2')
    Add-Steps @(
        'Без питания прозвоните: между 3V3 и GND нет короткого замыкания; между 5V и GND нет короткого замыкания.',
        'Подайте питание по Micro‑USB без датчиков. Измерьте: 3,3 В = примерно 3,2–3,4 В; 5 В = примерно 4,8–5,2 В.',
        'Отключите USB. Подключите только SHT85, включите и проверьте адрес I²C 0x44.',
        'Снова отключите USB. Добавьте SCD30, включите и проверьте адрес 0x61.',
        'Если плата или провод заметно нагревается, сразу отключите питание.'
    )

    Add-Callout -Title 'Длина I²C на первом стенде' -Body 'Держите SDA и SCL короче 30–50 см, прокладывайте рядом с GND и не ведите их параллельно проводам вентилятора. Для длинных линий в коровнике I²C не подходит — позже нужен RS‑485/Modbus.' -Fill $amber -Border 0x1B7CC1

    # Node 1 I2C and ZE03
    [void](Add-Para -Text '5. Сборка узла №1: климат, NH₃ и контроль тока' -Style 'Heading 1')
    [void](Add-Para -Text 'Сначала повторите подключения SHT85 и SCD30 из раздела 4. Затем добавляйте INA219 и ZE03 по одному, всегда при отключённом питании.' -After 8)

    [void](Add-Para -Text 'INA219 на общей шине I²C' -Style 'Heading 2')
    $rows = @(
        @('INA219 VCC', 'ESP32 физ. 1', '3,3 В'),
        @('INA219 GND', 'ESP32 физ. 6', 'GND'),
        @('INA219 SDA', 'ESP32 физ. 3', 'GPIO18 / SDA'),
        @('INA219 SCL', 'ESP32 физ. 5', 'GPIO23 / SCL'),
        @('INA219 VIN+', 'к предохранителю и +12 В', 'Вход тока вентилятора'),
        @('INA219 VIN−', 'к плюсу вентилятора', 'Выход после шунта')
    )
    [void](Add-Table -Headers @('Контакт INA219','Куда','Примечание') -Rows $rows -Widths @(1.65,2.15,2.70))
    [void](Add-Para -Text 'Ожидаемый адрес INA219 — 0x40. Силовые клеммы VIN+/VIN− включаются последовательно в плюсовой провод вентилятора; они не заменяют VCC/GND логической части.' -After 8)

    [void](Add-Para -Text 'ZE03‑NH3 по UART' -Style 'Heading 2')
    $rows = @(
        @('ZE03 VCC', 'ESP32 физ. 2', '5 В; у датчика допуск 5 ± 0,1 В'),
        @('ZE03 GND', 'ESP32 физ. 6', 'Общая земля'),
        @('ZE03 TXD', 'ESP32 физ. 11', 'Вход ESP32 GPIO19 — обязательное соединение'),
        @('ZE03 RXD', 'ESP32 физ. 40', 'Выход ESP32 GPIO25 — необязательно для активной передачи'),
        @('ZE03 VO', 'не подключать', 'Аналоговый выход в проекте не используется')
    )
    [void](Add-Table -Headers @('Контакт ZE03','Куда','Примечание') -Rows $rows -Widths @(1.65,1.85,3.00))

    Add-Callout -Title 'Критично для ZE03' -Body 'Не паяйте ножки самого газового модуля — используйте заказанное гнездо ZE03‑PIN. Не ориентируйтесь на цвет проводов: сверяйте подписи GND/VCC/VO/RXD/TXD на модуле и гнезде. Перед подключением измерьте 5 В прямо на конце кабеля.' -Fill $redFill -Border 0x5050C0
    Add-Bullets @(
        'UART: 9600 бод, 8 бит, 1 стоп‑бит, без чётности.',
        'По умолчанию ZE03 передаёт 9‑байтовый кадр примерно раз в секунду.',
        'Для NH₃ код газа в кадре — 0x02; штатный диапазон купленной версии — 0–100 ppm, разрешение 1 ppm.',
        'Не проверяйте датчик бытовым аммиаком, растворителем или чистящими средствами: это опасно и может повредить сенсор.'
    )

    # Power chain
    [void](Add-Para -Text '6. Вентилятор 12 В, INA219 и MOSFET LR7843' -Style 'Heading 1')
    Add-Callout -Title '230 В — только электрик' -Body 'Провода блока Mean Well со стороны сети нельзя соединять скруткой, открытой клеммой или внутри корпуса с датчиками. Электрик должен установить сетевой шнур, защиту, выключатель/предохранитель и ввод с разгрузкой в отдельной закрытой коробке.' -Fill $redFill -Border 0x5050C0

    [void](Add-Para -Text 'Маркировка Mean Well NPF‑40‑12' -Style 'Heading 2')
    $rows = @(
        @('Коричневый', 'AC/L', 'Фаза 230 В — подключает электрик'),
        @('Синий', 'AC/N', 'Ноль 230 В — подключает электрик'),
        @('Красный', 'Vo+', '+12 В постоянного тока'),
        @('Чёрный', 'Vo−', '0 В / минус 12 В')
    )
    [void](Add-Table -Headers @('Провод','Обозначение','Назначение') -Rows $rows -Widths @(1.45,1.35,3.70))
    [void](Add-Para -Text 'Перед подключением нагрузки электрик включает блок отдельно и измеряет выход: около 12 В постоянного тока. Если цвета или маркировка на вашем экземпляре отличаются — действует только шильдик самого блока.' -Bold $true -After 8)

    [void](Add-Para -Text 'Силовая цепь вентилятора' -Style 'Heading 2')
    Add-CodeBlock @'
Mean Well красный +12 В
        │
   предохранитель 1 А
        │
    INA219 VIN+
        │
    INA219 VIN−
        │
   вентилятор «+»

вентилятор «−» ─── MOSFET LOAD/OUT
Mean Well чёрный 0 В ─── MOSFET V−
Mean Well красный +12 В ─── MOSFET V+

ESP32 физ. 23 / GPIO14 ─── MOSFET PWM/S
GPIO14 ─── резистор 4,7 кОм ─── GND
ESP32 GND ─── MOSFET GND
ESP32 GND ─── Mean Well 0 В (общая точка для INA219)

Диод 1N4001 параллельно вентилятору:
полоса/катод ─── вентилятор «+»
без полосы/анод ─── вентилятор «−» со стороны MOSFET
'@
    Add-Bullets @(
        'Если у вентилятора два провода: красный обычно «+», чёрный «−», но проверьте наклейку.',
        'Если есть третий провод тахометра и четвёртый PWM — на первом тесте изолируйте их по отдельности и не подключайте.',
        'Диод обязателен для защиты ключа от выброса напряжения: полосой к плюсу вентилятора, другим выводом к минусу.',
        'Резистор 4,7 кОм между GPIO14 и GND удерживает MOSFET выключенным ещё до запуска прошивки.',
        'На LR7843 ориентируйтесь на надписи именно вашей платы: V+, V−, LOAD/OUT, PWM/S, GND; порядок клемм у клонов различается.',
        'Провод питания вентилятора и провод датчиков не укладывайте в один жгут.'
    )

    Add-Callout -Title 'Только стендовый вентилятор' -Body 'Компьютерный вентилятор и LR7843 подходят для имитации. Реальную ферменную вентиляцию включают через рассчитанный контактор или частотный привод с ручным режимом, аппаратной защитой и безопасным состоянием при отказе контроллера.' -Fill $amber -Border 0x1B7CC1

    Add-PageBreak

    # Firmware changes
    Write-Output 'Writing firmware and software sections'
    [void](Add-Para -Text '7. Проверка готовой прошивки' -Style 'Heading 1')
    [void](Add-Para -Text 'В версии 1.1 прошивка уже исправлена для Waveshare ESP32 One. Вручную переписывать разбор ZE03 или номера GPIO не нужно: перед загрузкой только сравните файл firmware/esp32-node/include/device_config.h со значениями ниже.' -After 8)

    [void](Add-Para -Text 'Распиновка' -Style 'Heading 2')
    Add-CodeBlock @'
#define I2C_SDA_PIN 18
#define I2C_SCL_PIN 23
#define ZE03_RX_PIN 19
#define ZE03_TX_PIN 25
#define FAN_PWM_PIN 14
#define SCD30_AUTOCALIBRATION 0
#define ENABLE_FAN_OUTPUT 1
#define ENABLE_FAN_SERIAL_TEST 0
'@

    [void](Add-Para -Text 'Чтение ZE03‑NH3' -Style 'Heading 2')
    [void](Add-Para -Text 'Код ниже уже находится в readZe03(). Правильный кадр активной передачи содержит 0x86 во втором байте, концентрацию в байтах 2–3, код NH₃ 0x02 в байте 4 и число знаков после запятой в байте 5. Значение старше 5 секунд помечается как недостоверное и не влияет на предупреждения.' -After 6)
    Add-CodeBlock @'
if (checksum == frame[8] && frame[1] == 0x86 &&
    frame[4] == 0x02 && frame[5] <= 2) {
  const uint16_t raw = (static_cast<uint16_t>(frame[2]) << 8) | frame[3];
  float scale = 1.0F;
  if (frame[5] == 1) scale = 0.1F;
  if (frame[5] == 2) scale = 0.01F;
  lastNh3 = static_cast<float>(raw) * scale;
  lastNh3At = millis();
}
'@

    [void](Add-Para -Text 'Безопасное состояние MOSFET при запуске' -Style 'Heading 2')
    [void](Add-Para -Text 'Прошивка уже переводит GPIO14 в LOW при каждом запуске. Аппаратный резистор 4,7 кОм к GND остаётся обязательным. Автоматического управления реальной вентиляцией нет.' -After 6)
    Add-CodeBlock @'
pinMode(FAN_PWM_PIN, OUTPUT);
setFanOutput(false);              // вентилятор выключен при старте

// Только после всех электрических проверок:
// 1) временно ENABLE_FAN_SERIAL_TEST = 1;
// 2) прошить; 3) в Serial Monitor: fan on / fan off;
// 4) после теста вернуть ENABLE_FAN_SERIAL_TEST = 0.
'@

    Add-Callout -Title 'Не прошивайте обе платы одним идентификатором' -Body 'У узлов должны быть разные DEVICE_ID, DEVICE_KEY и MQTT_TOPIC. Иначе приложение будет смешивать показания и защита от повторов начнёт отклонять пакеты.' -Fill $amber -Border 0x1B7CC1

    # Software
    [void](Add-Para -Text '8. Настройка компьютера, MQTT и двух ESP32' -Style 'Heading 1')
    [void](Add-Para -Text 'На первом MVP локальным шлюзом является компьютер, на котором запускается Docker‑система. ESP32 публикует данные прямо в Mosquitto; отдельный Raspberry Pi пока не требуется.' -After 8)

    [void](Add-Para -Text 'Запуск системы' -Style 'Heading 2')
    Add-Steps @(
        'Установите и запустите Docker Desktop.',
        'В корне проекта запустите файл ЗАПУСТИТЬ_ПОЛНУЮ_СИСТЕМУ.bat.',
        'После запуска откройте приложение по адресу http://localhost:3000.',
        'Чтобы тестовые данные не смешивались с реальными, выполните в терминале проекта: docker compose stop simulator.',
        'Узнайте IPv4‑адрес компьютера командой ipconfig. В secrets.h укажите этот адрес, а не localhost.',
        'Разрешите входящий TCP‑порт 1883 только для частной локальной сети Windows. Не открывайте его в интернет.'
    )

    [void](Add-Para -Text 'Настройки каждого узла' -Style 'Heading 2')
    $rows = @(
        @('Узел №1', 'SHT85=1; SCD30=1; ZE03=1; INA219=1; FAN_OUTPUT=1; FAN_SERIAL_TEST=0; PN532=0', 'Отдельные DEVICE_ID/KEY/TOPIC'),
        @('Узел №2', 'SHT85=1; SCD30=1; ZE03=0; INA219=0; FAN_OUTPUT=0; PN532=0', 'Другие DEVICE_ID/KEY/TOPIC')
    )
    [void](Add-Table -Headers @('Плата','Флаги в device_config.h','Секреты') -Rows $rows -Widths @(1.15,3.55,1.80))

    Add-Steps @(
        'В приложении откройте «Оборудование → ESP32 → Получить настройки» и создайте/получите настройки для первого узла.',
        'Скопируйте firmware/esp32-node/include/secrets.example.h в secrets.h; впишите Wi‑Fi, DEVICE_ID, DEVICE_KEY, MQTT_HOST, MQTT_PORT и MQTT_TOPIC.',
        'ESP32 поддерживает Wi‑Fi 2,4 ГГц. Компьютер и узлы должны находиться в одной локальной сети.',
        'В PlatformIO выберите проект firmware/esp32-node, подключите одну плату по USB и выполните Upload.',
        'Откройте Serial Monitor на 115200 бод и убедитесь, что нет циклических перезагрузок и появляются сообщения об отправке пакетов.',
        'Сохраните секреты узла №1 отдельно, затем повторите процедуру с другим DEVICE_ID/KEY/TOPIC для узла №2.'
    )

    Add-Callout -Title 'Секреты нельзя публиковать' -Body 'Файл secrets.h содержит пароль Wi‑Fi и ключ устройства. Не отправляйте его в общий архив, мессенджер или публичный репозиторий.' -Fill $amber -Border 0x1B7CC1

    # Commissioning
    [void](Add-Para -Text '9. Первый запуск по этапам' -Style 'Heading 1')
    [void](Add-Para -Text 'Не подключайте всё одновременно. Каждый следующий этап выполняйте только после успешного предыдущего.' -Bold $true -After 8)

    $rows = @(
        @('A', 'ESP32 без датчиков', 'Стабильные 3,3/5 В; плата определяется по USB; прошивка запускается'),
        @('B', 'Узел №2: SHT85', 'I²C 0x44; правдоподобные температура/влажность'),
        @('C', 'Узел №2: + SCD30', 'I²C 0x61; CO₂ появляется после прогрева'),
        @('D', 'Узел №1: I²C‑датчики', '0x40, 0x44, 0x61 видны одновременно'),
        @('E', 'Узел №1: + ZE03', 'Кадры 0x86; качество NH₃ = good; питание датчика 4,9–5,1 В'),
        @('F', '12 В без вентилятора', 'На выходе блока около 12 В; полярность проверена'),
        @('G', 'Вентилятор + INA219', 'Ток больше нуля при включении; провода и модули не греются'),
        @('H', 'MQTT и приложение', 'Оба узла MQTT LIVE; метрики приходят без симулятора'),
        @('I', 'Предупреждение', 'Безопасный тест CO₂/влажности создаёт и закрывает предупреждение')
    )
    [void](Add-Table -Headers @('Этап','Что подключено','Критерий успеха') -Rows $rows -Widths @(0.55,2.30,3.65))

    [void](Add-Para -Text 'Безопасные тесты отклонения' -Style 'Heading 2')
    Add-Bullets @(
        'CO₂: ненадолго подышите рядом с SCD30, не касаясь его; значение должно вырасти с задержкой.',
        'Влажность: поднесите к SHT85 влажный воздух на расстоянии, не допускайте капель и конденсата.',
        'Вентилятор: включите его на 10–20 секунд и убедитесь, что INA219 показывает ток.',
        'NH₃: не используйте химикаты. Для проверки чувствительности нужна сертифицированная газовая смесь и специалист.'
    )

    Add-Callout -Title 'После теста' -Body 'Оставьте два одинаковых SHT85 и два SCD30 рядом на 24–48 часов. Сравните расхождение и зафиксируйте базовые показания до установки по зонам.' -Fill $greenFill -Border 0x579B45

    # Physical placement
    [void](Add-Para -Text '10. Корпуса и размещение на ферме' -Style 'Heading 1')
    Add-Bullets @(
        'В герметичном IP65/IP68 корпусе размещайте ESP32, клеммы и силовую электронику, но не закрывайте газообмен датчиков.',
        'SHT85, SCD30 и ZE03 должны находиться в отдельном вентилируемом защитном кожухе с козырьком от брызг, пыли и насекомых.',
        'Не ставьте датчики прямо в струе вентилятора, у двери, под прямым солнцем, над обогревателем или там, где образуется конденсат.',
        'Для первого пилота размещайте датчики на высоте дыхательной зоны животных/работников и фиксируйте точку установки на схеме помещения.',
        'Кабельные вводы направляйте вниз; внутри корпуса оставляйте капельную петлю, чтобы вода не стекала на плату.',
        'Силовую часть 12/230 В отделяйте от сигнальной части физически; 230 В — только в отдельном закрытом отсеке.'
    )

    [void](Add-Para -Text 'Особенности датчиков' -Style 'Heading 2')
    $rows = @(
        @('SHT85', 'Не касаться защитной мембраны; не продувать сжатым воздухом; исключить капли.'),
        @('SCD30', 'Нужен свободный воздухообмен. При включении автокалибровки требуется периодический свежий воздух; в прошивке 1.1 она отключена.'),
        @('ZE03‑NH3', 'Не допускать конденсата, растворителей, красок, масел, сильной вибрации и высокой концентрации газа; не паять сам модуль.'),
        @('INA219/MOSFET', 'Оставить вентиляцию корпуса и доступ для осмотра клемм; после часа работы проверить нагрев.'),
        @('ESP32', 'Обеспечить устойчивый Wi‑Fi; не закрывать антенну металлом и не прижимать её к силовым проводам.')
    )
    [void](Add-Table -Headers @('Компонент','Как размещать') -Rows $rows -Widths @(1.25,5.25))

    Add-Callout -Title 'Калибровка SCD30' -Body 'В прошивке 1.1 автоматическая самокалибровка уже отключена. Не выполняйте принудительную калибровку «на 400 ppm» внутри коровника. Эталонную точку делают только на заведомо свежем воздухе после прогрева.' -Fill $amber -Border 0x1B7CC1

    # Troubleshooting
    [void](Add-Para -Text '11. Если что‑то не работает' -Style 'Heading 1')
    $rows = @(
        @('ESP32 не определяется', 'Другой USB‑кабель/порт; драйвер CP2102; удержать BOOT при старте загрузки; отключить внешние модули.'),
        @('Нет ни одного I²C‑датчика', 'Проверить физ. 3 = SDA/GPIO18 и физ. 5 = SCL/GPIO23; общую землю; питание; перепутанные SDA/SCL.'),
        @('Есть 0x44, но нет 0x61', 'Проверить 5 В SCD30, SEL не должен быть на VDD, укоротить провода, подождать готовности измерения.'),
        @('Нет 0x40', 'Проверить VCC INA219 = 3,3 В и адресные перемычки A0/A1 в исходном состоянии.'),
        @('NH₃ нет или качество bad', 'Проверить ZE03 TXD → физ. 11/GPIO19, общую землю, 5 ± 0,1 В и 9600 8N1; кадр 0x86 должен приходить не реже одного раза за 5 секунд.'),
        @('Ток вентилятора 0 А', 'INA219 должен стоять последовательно: +12 → VIN+ → VIN− → вентилятор «+».'),
        @('Вентилятор всегда включён', 'Проверить LOAD/V−/V+ по надписям модуля, PWM/S = LOW при старте, общую землю, отсутствие замыкания.'),
        @('ESP32 перезагружается при пуске', 'Развести питание 5 и 12 В, сделать общую землю одной точкой, укоротить силовые провода, проверить просадку 5 В.'),
        @('MQTT OFFLINE', 'MQTT_HOST = IPv4 компьютера, не localhost; одна сеть 2,4 ГГц; Docker запущен; порт 1883 разрешён в частной сети.'),
        @('Данные дублируются', 'Остановить simulator; проверить уникальные DEVICE_ID/KEY/TOPIC двух плат.')
    )
    [void](Add-Table -Headers @('Симптом','Что проверить') -Rows $rows -Widths @(1.70,4.80))

    [void](Add-Para -Text 'Когда сразу отключать питание' -Style 'Heading 2')
    Add-Bullets @(
        'запах перегрева, дым, искра, потрескивание;',
        'любая плата или клемма быстро становится горячей;',
        'на 3,3‑вольтовой линии больше 3,5 В; на линии ZE03 вне 4,9–5,1 В;',
        '12 В перепутаны по полярности или попали на GPIO/VCC датчика;',
        'влага внутри корпуса или конденсат на датчике.'
    )

    Add-PageBreak

    # Optional components
    [void](Add-Para -Text '12. Что делать с PN532/NFC и USB–RS485' -Style 'Heading 1')
    [void](Add-Para -Text 'Эти компоненты не нужны для первой рабочей цепочки датчик → MQTT → приложение. Их лучше подключать после стабильной работы двух основных узлов.' -After 8)

    [void](Add-Para -Text 'PN532/NFC — второй этап' -Style 'Heading 2')
    $rows = @(
        @('VCC', 'ESP32 физ. 1', '3,3 В'),
        @('GND', 'ESP32 физ. 6', 'GND'),
        @('SDA', 'ESP32 физ. 3', 'GPIO18 / общая I²C'),
        @('SCL', 'ESP32 физ. 5', 'GPIO23 / общая I²C'),
        @('IRQ', 'ESP32 физ. 18', 'GPIO4'),
        @('RST/RESET', 'ESP32 физ. 24', 'GPIO5')
    )
    [void](Add-Table -Headers @('PN532','Куда','Сигнал') -Rows $rows -Widths @(1.45,2.15,2.90))
    Add-Bullets @(
        'На модуле PN532 переключатели/перемычки должны быть выставлены в режим I²C по маркировке конкретной платы.',
        'В device_config.h включите ENABLE_PN532 1 только после проверки климата.',
        'Ожидаемый I²C‑адрес PN532 — 0x24; текущая прошивка пока только выводит UID карты в Serial Monitor.'
    )

    [void](Add-Para -Text 'Изолированный USB–RS485 — сохранить для следующего этапа' -Style 'Heading 2')
    Add-Bullets @(
        'Сейчас ни SHT85, ни INA219, ни ZE03 в выбранной схеме не требуют USB–RS485.',
        'SCD30 в этой сборке работает по I²C. Не подключайте его одновременно к I²C и Modbus.',
        'Преобразователь пригодится для будущих промышленных датчиков на длинной линии: A↔A, B↔B, экран/земля по проекту линии, оконечные резисторы на концах.'
    )

    Add-Callout -Title 'Порядок развития' -Body 'Сначала добейтесь недели стабильных данных от двух узлов. Затем добавляйте PN532, после этого — RS‑485‑датчики и только потом управление реальным оборудованием через промышленную автоматику.' -Fill $greenFill -Border 0x579B45

    Add-PageBreak

    # Acceptance checklist and sources
    Write-Output 'Writing final checklist'
    [void](Add-Para -Text '13. Итоговый чек‑лист приёмки' -Style 'Heading 1')
    Add-Bullets @(
        '☐ Маркировка контроллера — Waveshare ESP32 One; ориентация 40‑pin проверена.',
        '☐ На узле №2 видны I²C‑адреса 0x44 и 0x61.',
        '☐ На узле №1 видны 0x40, 0x44 и 0x61.',
        '☐ ZE03 получает 4,9–5,1 В и передаёт корректные кадры 0x86.',
        '☐ Два узла имеют разные DEVICE_ID, DEVICE_KEY и MQTT_TOPIC.',
        '☐ Симулятор остановлен; в приложении оба устройства показывают MQTT LIVE.',
        '☐ Вентилятор по умолчанию выключен, включается тестовой командой и даёт ненулевой ток INA219.',
        '☐ Провода, клеммы, MOSFET и INA219 не нагреваются после 30 минут стендовой работы.',
        '☐ Отключение одного ESP32 приводит к корректному статусу offline/предупреждению.',
        '☐ Датчики защищены от брызг, но имеют свободный воздухообмен.',
        '☐ 230‑вольтовая часть закрыта и принята электриком.',
        '☐ NH₃ не используется как единственная аварийная защита.'
    )

    [void](Add-Para -Text 'Полезные первоисточники' -Style 'Heading 2')
    Add-LinkLine -Label 'Waveshare ESP32 One — официальная электрическая схема' -Url 'https://files.waveshare.com/upload/a/a1/ESP32_One_Sch.pdf'
    Add-LinkLine -Label 'Sensirion SCD30 — официальный datasheet' -Url 'https://admin.sensirion.com/media/documents/4EAF6AF8/61652C3C/Sensirion_CO2_Sensors_SCD30_Datasheet.pdf'
    Add-LinkLine -Label 'Sensirion SHT85 — официальный datasheet' -Url 'https://admin.sensirion.com/media/documents/4B40CEF3/640B2346/Sensirion_Humidity_Sensors_SHT85_Datasheet.pdf'
    Add-LinkLine -Label 'Winsen ZE03 — руководство пользователя V3.0' -Url 'https://files.rct.ru/pdf/sensor/ze03.pdf'
    Add-LinkLine -Label 'Mean Well NPF‑40 — официальная спецификация' -Url 'https://www.meanwell.com/Upload/PDF/NPF-40/NPF-40-SPEC.PDF'

    [void](Add-Para -Text 'Файлы проекта, к которым относится инструкция' -Style 'Heading 2')
    Add-Bullets @(
        'firmware/esp32-node/include/device_config.h — номера GPIO и включение датчиков;',
        'firmware/esp32-node/include/secrets.h — Wi‑Fi и индивидуальные данные узла;',
        'firmware/esp32-node/src/main.cpp — чтение датчиков и отправка MQTT;',
        'ЗАПУСТИТЬ_ПОЛНУЮ_СИСТЕМУ.bat — запуск локального сервера;',
        'docker-compose.yml — Mosquitto, FastAPI, PostgreSQL, симулятор и приложение.'
    )

    Add-Callout -Title 'Перед самым первым включением' -Body 'Лучший способ исключить ошибку — разложить оборудование на столе, подключить всё без питания и сфотографировать крупно: обе стороны ESP32, SHT85, SCD30, ZE03 с гнездом, INA219, LR7843 и все клеммы. По этим фотографиям можно сделать финальную проверку провод‑в‑провод.' -Fill $lightBlue -Border $blue

    # Update fields and save
    Write-Output 'Updating fields and saving'
    foreach ($toc in $doc.TablesOfContents) { [void]$toc.Update() }
    foreach ($field in $doc.Fields) { [void]$field.Update() }
    $doc.SaveAs2($outputPath, $wdFormatDocumentDefault)
    $doc.Close($false)
    Write-Output 'Saved successfully'
    Write-Output $outputPath
}
finally {
    if ($doc) {
        try { [void][System.Runtime.InteropServices.Marshal]::FinalReleaseComObject($doc) } catch {}
    }
    $word.Quit()
    [void][System.Runtime.InteropServices.Marshal]::FinalReleaseComObject($word)
    [GC]::Collect()
    [GC]::WaitForPendingFinalizers()
}
