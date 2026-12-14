param(
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"

$RepositoryRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$RegistryPath = Join-Path $RepositoryRoot "docs\standards\model-registry.md"
$ProductXmlUrl = "https://downloadcenter.nikonimglib.com/en/0/product_data.xml"
$DownloadCenterBase = "https://downloadcenter.nikonimglib.com"
$ProductHistoryUrls = @(
    "https://imaging.nikon.com/imaging/information/products_history/1990/",
    "https://imaging.nikon.com/imaging/information/products_history/2000/",
    "https://imaging.nikon.com/imaging/information/products_history/2010/"
)

Add-Type -AssemblyName System.Web

$downloadResponse = Invoke-WebRequest -Uri $ProductXmlUrl -UseBasicParsing

if ($downloadResponse.StatusCode -ne 200) {
    throw "Nikon Download Center product index returned HTTP $($downloadResponse.StatusCode)."
}

$xml = [xml]$downloadResponse.Content
$compactCategories = @(
    $xml.products.category |
        Where-Object { $_.name -eq "Compact Digital Cameras" }
)

if ($compactCategories.Count -ne 1) {
    throw "Expected exactly one Nikon Compact Digital Cameras category; found $($compactCategories.Count)."
}

$downloadRecords = @{}

foreach ($familyCategory in $compactCategories[0].category) {
    foreach ($product in $familyCategory.product) {
        $name = ([string]$product.name).Trim()
        $href = ([string]$product.href).Trim()

        if ([string]::IsNullOrWhiteSpace($name) -or [string]::IsNullOrWhiteSpace($href)) {
            throw "Download Center returned an identity or URL that could not be resolved safely."
        }

        if ($downloadRecords.ContainsKey($name)) {
            throw "Duplicate/conflicting Nikon Download Center identity: $name"
        }

        $downloadRecords[$name] = [PSCustomObject]@{
            Family = [string]$familyCategory.name
            Url = $DownloadCenterBase + $href
        }
    }
}

if ($downloadRecords.Count -lt 1) {
    throw "No Nikon Compact Digital Cameras records were discovered."
}

$historyRecords = @{}

foreach ($historyUrl in $ProductHistoryUrls) {
    $historyResponse = Invoke-WebRequest -Uri $historyUrl -UseBasicParsing

    if ($historyResponse.StatusCode -ne 200) {
        throw "Nikon Product History page returned HTTP $($historyResponse.StatusCode): $historyUrl"
    }

    $matches = [regex]::Matches(
        $historyResponse.Content,
        '<h3[^>]*class="[^"]*c-link-block-row__item__title[^"]*"[^>]*>(.*?)</h3>'
    )

    foreach ($match in $matches) {
        $identity = [regex]::Replace($match.Groups[1].Value, "<[^>]+>", " ")
        $identity = [System.Web.HttpUtility]::HtmlDecode($identity)
        $identity = ([regex]::Replace($identity, "\s+", " ")).Trim()

        if ($identity -notmatch "^COOLPIX [A-Za-z0-9]+$") {
            continue
        }

        if (-not $historyRecords.ContainsKey($identity)) {
            $historyRecords[$identity] = [System.Collections.Generic.HashSet[string]]::new()
        }

        [void]$historyRecords[$identity].Add($historyUrl)
    }
}

function Get-NikonPageText {
    param(
        [string]$Url,
        [string]$ExpectedArticleId,
        [string]$ExpectedTitle,
        [string]$SourceName
    )

    $webClient = New-Object System.Net.WebClient
    $webClient.Encoding = [System.Text.Encoding]::UTF8
    try {
        $content = $webClient.DownloadString($Url)
    }
    catch {
        throw "$SourceName could not be retrieved: $($_.Exception.Message)"
    }
    finally {
        $webClient.Dispose()
    }

    $text = [regex]::Replace($content, "<[^>]+>", " ")
    $text = [System.Web.HttpUtility]::HtmlDecode($text)
    $text = ([regex]::Replace($text, "\s+", " ")).Trim()

    if (-not [string]::IsNullOrWhiteSpace($ExpectedArticleId) -and
        $text -notmatch [regex]::Escape($ExpectedArticleId)) {
        throw "$SourceName did not contain expected article ID $ExpectedArticleId. Source structure may have changed."
    }

    if (-not [string]::IsNullOrWhiteSpace($ExpectedTitle) -and
        $text -notmatch [regex]::Escape($ExpectedTitle)) {
        throw "$SourceName did not contain expected title '$ExpectedTitle'. Source structure may have changed."
    }

    return [PSCustomObject]@{
        Text = $text
        Content = $content
    }
}

function Get-JapanCoolpixCompatibilityIdentities {
    param(
        [string]$Text,
        [string]$CoolpixStartMarker,
        [string]$CoolpixEndMarker,
        [string]$SourceName
    )

    $start = $Text.IndexOf($CoolpixStartMarker, [System.StringComparison]::Ordinal)
    $end = $Text.IndexOf($CoolpixEndMarker, [System.StringComparison]::Ordinal)

    if ($start -lt 0 -or $end -lt 0 -or $end -le $start) {
        throw "$SourceName did not contain the expected COOLPIX-to-section boundaries."
    }

    $coolpixText = $Text.Substring($start, $end - $start)
    $pattern = "(?<![A-Za-z0-9])(?:A[0-9]+[A-Za-z]*(?:pj|c|s)?|B[0-9]+[A-Za-z]*|P[0-9]+[A-Za-z]*|S[0-9]+[A-Za-z]*(?:pj|c|s)?|AW[0-9]+[A-Za-z]*|L[0-9]+[A-Za-z]*|W[0-9]+[A-Za-z]*|E[0-9]+[A-Za-z]*|SQ|A)(?![A-Za-z0-9])"
    $matches = [regex]::Matches($coolpixText, $pattern)
    $names = [System.Collections.Generic.HashSet[string]]::new([System.StringComparer]::Ordinal)

    foreach ($match in $matches) {
        [void]$names.Add("COOLPIX " + $match.Value)
    }

    if ($names.Count -lt 1) {
        throw "$SourceName contained no recognizable identities in its COOLPIX section."
    }

    return [PSCustomObject]@{
        Names = $names
        RawOccurrences = $matches.Count
    }
}

function Get-EuropeCoolpixSupportIdentities {
    param(
        [string]$Text,
        [string]$Content,
        [string]$MatrixKind,
        [string]$SourceName
    )

    $names = [System.Collections.Generic.HashSet[string]]::new([System.StringComparer]::Ordinal)
    $rawOccurrences = 0

    function Convert-TableText([string]$Html) {
        $plain = [regex]::Replace($Html, "<[^>]+>", " ")
        $plain = [System.Web.HttpUtility]::HtmlDecode($plain)
        return ([regex]::Replace($plain, "\s+", " ")).Trim()
    }

    function Add-CameraTokens([string]$CameraText, [bool]$AllowBareNumbers, [System.Collections.Generic.HashSet[string]]$Names) {
        $pattern = "(?<![A-Za-z0-9])(?:A[0-9]+[A-Za-z]*(?:pj|c|s)?|B[0-9]+[A-Za-z]*|P[0-9]+[A-Za-z]*|S[0-9]+[A-Za-z]*(?:pj|c|s)?|AW[0-9]+[A-Za-z]*|L[0-9]+[A-Za-z]*|W[0-9]+[A-Za-z]*|E[0-9]+[A-Za-z]*|SQ|A)(?![A-Za-z0-9])"

        if ($AllowBareNumbers) {
            $pattern = "(?<![A-Za-z0-9])(?:A[0-9]+[A-Za-z]*(?:pj|c|s)?|B[0-9]+[A-Za-z]*|P[0-9]+[A-Za-z]*|S[0-9]+[A-Za-z]*(?:pj|c|s)?|AW[0-9]+[A-Za-z]*|L[0-9]+[A-Za-z]*|W[0-9]+[A-Za-z]*|E[0-9]+[A-Za-z]*|SQ|A|[0-9]{3,4})(?![A-Za-z0-9])"
        }

        foreach ($match in [regex]::Matches($CameraText, $pattern)) {
            [void]$Names.Add("COOLPIX " + $match.Value)
        }
        return [regex]::Matches($CameraText, $pattern).Count
    }

    if ($MatrixKind -eq "USB") {
        $tableMatches = [regex]::Matches(
            $Content,
            '<table\b[^>]*class="[^"]*dotted_table[^"]*"[^>]*>.*?</table>',
            [System.Text.RegularExpressions.RegexOptions]::IgnoreCase -bor [System.Text.RegularExpressions.RegexOptions]::Singleline
        )

        if ($tableMatches.Count -lt 1) {
            throw "$SourceName did not contain the expected Nikon USB matrix tables."
        }

        foreach ($tableMatch in $tableMatches) {
            $rowMatches = [regex]::Matches(
                $tableMatch.Value,
                '<tr\b[^>]*>.*?</tr>',
                [System.Text.RegularExpressions.RegexOptions]::IgnoreCase -bor [System.Text.RegularExpressions.RegexOptions]::Singleline
            )
            if ($rowMatches.Count -lt 1) { continue }

            $headerCells = [regex]::Matches(
                $rowMatches[0].Value,
                '<td\b[^>]*>(.*?)</td>',
                [System.Text.RegularExpressions.RegexOptions]::IgnoreCase -bor [System.Text.RegularExpressions.RegexOptions]::Singleline
            )
            if ($headerCells.Count -lt 1) { continue }

            $header = Convert-TableText($headerCells[0].Groups[1].Value)
            if ($header -notmatch "^COOLPIX(?:\s|$)") { continue }

            $allowBareNumbers = $header -match "(?i)^COOLPIX\s+Other Models$"

            for ($rowIndex = 1; $rowIndex -lt $rowMatches.Count; $rowIndex++) {
                $cells = [regex]::Matches(
                    $rowMatches[$rowIndex].Value,
                    '<td\b[^>]*>(.*?)</td>',
                    [System.Text.RegularExpressions.RegexOptions]::IgnoreCase -bor [System.Text.RegularExpressions.RegexOptions]::Singleline
                )
                if ($cells.Count -lt 1) { continue }

                $cameraText = Convert-TableText($cells[0].Groups[1].Value)
                $rawOccurrences += Add-CameraTokens $cameraText $allowBareNumbers $names
            }
        }
    }
    elseif ($MatrixKind -eq "Power") {
        $tableMatch = [regex]::Match(
            $Content,
            '<table\b[^>]*class="[^"]*dotted_table[^"]*"[^>]*>.*?</table>',
            [System.Text.RegularExpressions.RegexOptions]::IgnoreCase -bor [System.Text.RegularExpressions.RegexOptions]::Singleline
        )
        if (-not $tableMatch.Success) {
            throw "$SourceName did not contain the expected Nikon power-matrix table."
        }

        $currentCoolpixCategory = $false
        $allowBareNumbers = $false
        foreach ($rowMatch in [regex]::Matches(
            $tableMatch.Value,
            '<tr\b[^>]*>.*?</tr>',
            [System.Text.RegularExpressions.RegexOptions]::IgnoreCase -bor [System.Text.RegularExpressions.RegexOptions]::Singleline
        )) {
            $cells = [regex]::Matches(
                $rowMatch.Value,
                '<td\b[^>]*>(.*?)</td>',
                [System.Text.RegularExpressions.RegexOptions]::IgnoreCase -bor [System.Text.RegularExpressions.RegexOptions]::Singleline
            )
            if ($cells.Count -lt 1) { continue }

            $firstCell = Convert-TableText($cells[0].Groups[1].Value)

            if ($firstCell -match "^COOLPIX(?:\s|$)") {
                $currentCoolpixCategory = $true
                $allowBareNumbers = $firstCell -match "(?i)^COOLPIX\s+Other Models$"
                continue
            }

            if (-not $currentCoolpixCategory) { continue }

            $rawOccurrences += Add-CameraTokens $firstCell $allowBareNumbers $names
        }
    }
    else {
        throw "$SourceName has an unsupported matrix kind."
    }

    if ($Text -notmatch "(?i)COOLPIX") {
        throw "$SourceName did not contain an expected COOLPIX structural anchor."
    }

    if ($names.Count -lt 1) {
        throw "$SourceName contained no recognizable identities in its COOLPIX matrix tables."
    }

    return [PSCustomObject]@{
        Names = $names
        RawOccurrences = $rawOccurrences
    }
}

$nxStudioUrl = "https://nij.nikon.com/support/faq/products/article?articleNo=000060833"
$viewNxUrl = "https://search.nikon-image.com/support/faq/products/article?articleNo=000054105"
$usbUrl = "https://www.nikonimgsupport.com/eu/BV_article?configured=1&setRedirect=true&articleNo=000045149&ctry=gb&lang=en_GB"
$powerUrl = "https://www.nikonimgsupport.com/eu/BV_article?configured=1&setRedirect=true&articleNo=000044961&ctry=gb&lang=en_GB"
$legacyManualUrl = "https://nikonimglib.com/ManDL/index.html.en"

$nxStudioText = Get-NikonPageText `
    -Url $nxStudioUrl `
    -ExpectedArticleId "000060833" `
    -ExpectedTitle "" `
    -SourceName "Nikon Imaging Japan NX Studio compatibility list"
$nxStudioExtraction = Get-JapanCoolpixCompatibilityIdentities `
    -Text $nxStudioText.Text `
    -CoolpixStartMarker "COOLPIX" `
    -CoolpixEndMarker "KeyMission" `
    -SourceName "Nikon Imaging Japan NX Studio compatibility list"

$viewNxText = Get-NikonPageText `
    -Url $viewNxUrl `
    -ExpectedArticleId "000054105" `
    -ExpectedTitle "" `
    -SourceName "Nikon Imaging Japan FINAL ViewNX-i compatibility list"
$viewNxExtraction = Get-JapanCoolpixCompatibilityIdentities `
    -Text $viewNxText.Text `
    -CoolpixStartMarker "COOLPIX" `
    -CoolpixEndMarker "KeyMission" `
    -SourceName "Nikon Imaging Japan FINAL ViewNX-i compatibility list"

$usbText = Get-NikonPageText `
    -Url $usbUrl `
    -ExpectedArticleId "000045149" `
    -ExpectedTitle "Which Nikon USB cable do I need for my digital camera?" `
    -SourceName "Nikon Europe USB-cable compatibility matrix"
$usbExtraction = Get-EuropeCoolpixSupportIdentities `
    -Text $usbText.Text `
    -Content $usbText.Content `
    -MatrixKind "USB" `
    -SourceName "Nikon Europe USB-cable compatibility matrix"

$powerText = Get-NikonPageText `
    -Url $powerUrl `
    -ExpectedArticleId "000044961" `
    -ExpectedTitle "COOLPIX and Action Camera Battery, Charger and AC Adapter Compatibility" `
    -SourceName "Nikon Europe battery / charger / AC-adapter compatibility matrix"
$powerExtraction = Get-EuropeCoolpixSupportIdentities `
    -Text $powerText.Text `
    -Content $powerText.Content `
    -MatrixKind "Power" `
    -SourceName "Nikon Europe battery / charger / AC-adapter compatibility matrix"

$batch2SourceNames = [ordered]@{}
$batch2SourceNames["NX Studio"] = [PSCustomObject]@{
    Family = "Nikon Imaging Japan NX Studio compatibility"
    Url = $nxStudioUrl
    Extraction = $nxStudioExtraction
}
$batch2SourceNames["ViewNX-i"] = [PSCustomObject]@{
    Family = "Nikon Imaging Japan FINAL ViewNX-i compatibility"
    Url = $viewNxUrl
    Extraction = $viewNxExtraction
}
$batch2SourceNames["USB"] = [PSCustomObject]@{
    Family = "Nikon Europe USB-cable compatibility"
    Url = $usbUrl
    Extraction = $usbExtraction
}
$batch2SourceNames["Power"] = [PSCustomObject]@{
    Family = "Nikon Europe battery / charger / AC-adapter compatibility"
    Url = $powerUrl
    Extraction = $powerExtraction
}

$batch2SupportRecords = @{}
foreach ($sourceEntry in $batch2SourceNames.Values) {
    foreach ($name in $sourceEntry.Extraction.Names) {
        if (-not $batch2SupportRecords.ContainsKey($name)) {
            $batch2SupportRecords[$name] = [System.Collections.Generic.HashSet[string]]::new([System.StringComparer]::Ordinal)
        }
        [void]$batch2SupportRecords[$name].Add($sourceEntry.Url)
    }
}

$batch2ApprovedIdentityEvidence = @{
    "COOLPIX L24" = @(
        $usbUrl,
        $powerUrl,
        "https://www.nikonusa.com/p/coolpix-l24/26240/overview",
        "https://www.nikonusa.com/press-room/nikons-newest-coolpix-digital",
        "https://www.nikonusa.com/pdf/manuals/kie88335f7869dfuejdl=-cww2/L24_EN.pdf"
    )
    "COOLPIX L310" = @(
        $usbUrl,
        "https://www.nikonusa.com/p/coolpix-l310/26331/overview",
        "https://www.nikonusa.com/pdf/manuals/coolpix/L310_EN.pdf"
    )
    "COOLPIX S3200" = @(
        $usbUrl,
        $powerUrl,
        "https://www.nikonusa.com/p/coolpix-s3200/26339/overview"
    )
}

if ($historyRecords.Count -lt 1) {
    throw "No strict Nikon Product History camera identities were discovered."
}

$allNames = [System.Collections.Generic.HashSet[string]]::new(
    [System.StringComparer]::Ordinal
)
foreach ($name in $downloadRecords.Keys) { [void]$allNames.Add($name) }
foreach ($name in $historyRecords.Keys) { [void]$allNames.Add($name) }

$batch1Names = [System.Collections.Generic.HashSet[string]]::new(
    [System.StringComparer]::Ordinal
)
foreach ($name in $allNames) { [void]$batch1Names.Add($name) }

foreach ($approvedName in $batch2ApprovedIdentityEvidence.Keys) {
    [void]$allNames.Add($approvedName)
}

$downloadOnlyCount = @($allNames | Where-Object { $downloadRecords.ContainsKey($_) -and -not $historyRecords.ContainsKey($_) }).Count
$historyOnlyCount = @($allNames | Where-Object { $historyRecords.ContainsKey($_) -and -not $downloadRecords.ContainsKey($_) }).Count
$bothCount = @($allNames | Where-Object { $downloadRecords.ContainsKey($_) -and $historyRecords.ContainsKey($_) }).Count

$batch2Union = [System.Collections.Generic.HashSet[string]]::new(
    [System.StringComparer]::Ordinal
)
foreach ($sourceEntry in $batch2SourceNames.Values) {
    foreach ($name in $sourceEntry.Extraction.Names) {
        [void]$batch2Union.Add($name)
    }
}

$batch2OverlapCount = @($batch2Union | Where-Object { $batch1Names.Contains($_) }).Count
$batch2AbsentNames = @($batch2Union | Where-Object { -not $batch1Names.Contains($_) } | Sort-Object)
$existingIdentityProvenanceCount = @(
    $batch1Names | Where-Object { $batch2SupportRecords.ContainsKey($_) }
).Count

$approvedVariants = @{
    "COOLPIX S7c" = [PSCustomObject]@{ Canonical = "COOLPIX S7"; Distinction = "Wireless / COOLPIX CONNECT variant" }
    "COOLPIX S50c" = [PSCustomObject]@{ Canonical = "COOLPIX S50"; Distinction = "Wireless / COOLPIX CONNECT variant; other documented configuration differences are preserved outside this catalog only" }
    "COOLPIX S51c" = [PSCustomObject]@{ Canonical = "COOLPIX S51"; Distinction = "Wireless / my Picturetown variant" }
    "COOLPIX S52c" = [PSCustomObject]@{ Canonical = "COOLPIX S52"; Distinction = "Wireless / my Picturetown variant" }
    "COOLPIX S610c" = [PSCustomObject]@{ Canonical = "COOLPIX S610"; Distinction = "Wireless / WPS / my Picturetown variant" }
    "COOLPIX AW100s" = [PSCustomObject]@{ Canonical = "COOLPIX AW100"; Distinction = "Regional/configuration variant; exact substantive difference remains unresolved" }
    "COOLPIX AW110s" = [PSCustomObject]@{ Canonical = "COOLPIX AW110"; Distinction = "Regional/configuration variant; Nikon explicitly documents lack of POI information and world map relative to COOLPIX AW110" }
}

$approvedHistoricalIdentities = @{
    "COOLPIX E100" = "COOLPIX 100"
    "COOLPIX E2000" = "COOLPIX 2000"
    "COOLPIX E2100" = "COOLPIX 2100"
    "COOLPIX E2200" = "COOLPIX 2200"
    "COOLPIX E2500" = "COOLPIX 2500"
    "COOLPIX E300" = "COOLPIX 300"
    "COOLPIX E3100" = "COOLPIX 3100"
    "COOLPIX E3200" = "COOLPIX 3200"
    "COOLPIX E3500" = "COOLPIX 3500"
    "COOLPIX E3700" = "COOLPIX 3700"
    "COOLPIX E4100" = "COOLPIX 4100"
    "COOLPIX E4200" = "COOLPIX 4200"
    "COOLPIX E4300" = "COOLPIX 4300"
    "COOLPIX E4500" = "COOLPIX 4500"
    "COOLPIX E4800" = "COOLPIX 4800"
    "COOLPIX E5000" = "COOLPIX 5000"
    "COOLPIX E5200" = "COOLPIX 5200"
    "COOLPIX E5400" = "COOLPIX 5400"
    "COOLPIX E5600" = "COOLPIX 5600"
    "COOLPIX E5700" = "COOLPIX 5700"
    "COOLPIX E5900" = "COOLPIX 5900"
    "COOLPIX E600" = "COOLPIX 600"
    "COOLPIX E700" = "COOLPIX 700"
    "COOLPIX E7600" = "COOLPIX 7600"
    "COOLPIX E775" = "COOLPIX 775"
    "COOLPIX E7900" = "COOLPIX 7900"
    "COOLPIX E800" = "COOLPIX 800"
    "COOLPIX E8400" = "COOLPIX 8400"
    "COOLPIX E8700" = "COOLPIX 8700"
    "COOLPIX E880" = "COOLPIX 880"
    "COOLPIX E8800" = "COOLPIX 8800"
    "COOLPIX E885" = "COOLPIX 885"
    "COOLPIX E900" = "COOLPIX 900"
    "COOLPIX E910" = "COOLPIX 910"
    "COOLPIX E950" = "COOLPIX 950"
    "COOLPIX E990" = "COOLPIX 990"
    "COOLPIX E995" = "COOLPIX 995"
}

$approvedAdditionalCanonicalIdentities = @(
    "COOLPIX 910"
    "COOLPIX 7900"
    "COOLPIX 8400"
    "COOLPIX P1"
    "COOLPIX S1000pj"
    "COOLPIX S203"
)

$approvedCanonicalIdentityEvidence = @{
    "COOLPIX 910" = @(
        "https://nij.nikon.com/cms/support/manual/coolpix/E910_%2810%2902.pdf"
    )
}

$approvedHistoricalIdentityEvidence = @{
    "COOLPIX E910" = @(
        "https://nij.nikon.com/cms/support/manual/coolpix/E910_%2810%2902.pdf"
    )
}

foreach ($name in $approvedAdditionalCanonicalIdentities) {
    [void]$allNames.Add($name)
}
foreach ($name in $approvedHistoricalIdentities.Keys) {
    [void]$allNames.Add($name)
}

$canonicalNames = [System.Collections.Generic.HashSet[string]]::new(
    [System.StringComparer]::Ordinal
)

foreach ($name in $allNames) {
    if ($approvedVariants.ContainsKey($name)) {
        [void]$canonicalNames.Add($approvedVariants[$name].Canonical)
    }
    elseif ($approvedHistoricalIdentities.ContainsKey($name)) {
        [void]$canonicalNames.Add($approvedHistoricalIdentities[$name])
    }
    else {
        [void]$canonicalNames.Add($name)
    }
}

# Existing research records are discovered dynamically. No model directory is
# created from catalog evidence.
$researchRecords = @{}
$modelsRoot = Join-Path $RepositoryRoot "models"

if (Test-Path -LiteralPath $modelsRoot) {
    foreach ($directory in (Get-ChildItem -LiteralPath $modelsRoot -Directory)) {
        $readme = Join-Path $directory.FullName "README.md"

        if (-not (Test-Path -LiteralPath $readme)) {
            throw "Existing model directory has no README.md: $($directory.FullName)"
        }

        $identity = (Get-Content -LiteralPath $readme -TotalCount 1).Trim()
        $identity = $identity -replace "^#\s+", ""

        if ([string]::IsNullOrWhiteSpace($identity) -or $identity -notmatch "^Nikon COOLPIX .+") {
            throw "Unexpected existing model identity in $readme`: $identity"
        }

        $catalogIdentity = $identity -replace "^Nikon ", ""

        if ($researchRecords.ContainsKey($catalogIdentity)) {
            throw "Duplicate/conflicting research-record identity: $catalogIdentity"
        }

        $researchRecords[$catalogIdentity] = "models/$($directory.Name)/"
    }
}

$sourceChecked = Get-Date -Format "yyyy-MM-dd"
$lines = [System.Collections.Generic.List[string]]::new()

$lines.Add("# Model registry")
$lines.Add("")
$lines.Add("This registry catalogs exact Nikon product identities independently identified from authoritative Nikon sources. Cataloging a product identity does not mean that the project has committed to researching it. Under D-12, a model folder is created only after a research commitment and completion of the applicable intake process.")
$lines.Add("")
$lines.Add("| Exact Nikon product identity | Project identifier | Canonical COOLPIX model | Relationship | Documented variant distinction or unresolved note | Family | Authoritative source URLs | Source family/families | Catalog state | Research record exists | Research state/reference | Sources last checked | Model folder |")
$lines.Add("|---|---|---|---|---|---|---|---|---|---|---|---|---|")

foreach ($name in ($allNames | Sort-Object)) {
    $projectId = ($name -replace "^COOLPIX\s+", "").ToLowerInvariant()

    $canonical = $name
    $relationship = "Canonical product identity"
    $distinction = "Not a cataloged variant"

    if ($approvedVariants.ContainsKey($name)) {
        $canonical = $approvedVariants[$name].Canonical
        $relationship = "Variant of $($approvedVariants[$name].Canonical)"
        $distinction = $approvedVariants[$name].Distinction
    }
    elseif ($approvedHistoricalIdentities.ContainsKey($name)) {
        $canonical = $approvedHistoricalIdentities[$name]
        $relationship = "Alternate historical identity of $canonical"
        $distinction = "Approved historical identity relationship; no meaning inferred for 'E'"
    }

    $family = "UNKNOWN"
    $sources = [System.Collections.Generic.List[string]]::new()
    $sourceFamilies = [System.Collections.Generic.List[string]]::new()

    if ($downloadRecords.ContainsKey($name)) {
        $family = $downloadRecords[$name].Family
        $sources.Add("[Nikon Download Center]($($downloadRecords[$name].Url))")
        $sourceFamilies.Add("Nikon Download Center product index")
    }

    if ($historyRecords.ContainsKey($name)) {
        foreach ($historyUrl in ($historyRecords[$name] | Sort-Object)) {
            $label = "Nikon Product History " + ($historyUrl -replace '.*/products_history/([0-9]+)/.*', '$1')
            $sources.Add("[$label]($historyUrl)")
        }
        $sourceFamilies.Add("Nikon Product History")
    }

    foreach ($sourceEntry in $batch2SourceNames.Values) {
        if ($sourceEntry.Extraction.Names.Contains($name)) {
            $sources.Add("[$($sourceEntry.Family)]($($sourceEntry.Url))")
            $sourceFamilies.Add($sourceEntry.Family)
        }
    }

    if ($batch2ApprovedIdentityEvidence.ContainsKey($name)) {
        foreach ($evidenceUrl in $batch2ApprovedIdentityEvidence[$name]) {
            if ($evidenceUrl -eq $usbUrl) {
                continue
            }
            if ($evidenceUrl -eq $powerUrl) {
                continue
            }
            $label = "Nikon USA product or launch evidence"
            if ($evidenceUrl -match "/pdf/manuals/") {
                $label = "Nikon USA product manual"
            }
            elseif ($evidenceUrl -match "/p/coolpix-") {
                $label = "Nikon USA archived product page"
            }
            elseif ($evidenceUrl -match "/press-room/") {
                $label = "Nikon USA launch evidence"
            }
            $sources.Add("[$label]($evidenceUrl)")
        }
    }

    if ($approvedCanonicalIdentityEvidence.ContainsKey($name)) {
        foreach ($evidenceUrl in $approvedCanonicalIdentityEvidence[$name]) {
            $sources.Add("[Nikon Imaging Japan instruction manual]($evidenceUrl)")
            $sourceFamilies.Add("Nikon Imaging Japan instruction manual")
        }
    }

    if ($approvedHistoricalIdentityEvidence.ContainsKey($name)) {
        foreach ($evidenceUrl in $approvedHistoricalIdentityEvidence[$name]) {
            $sources.Add("[Nikon Imaging Japan instruction manual]($evidenceUrl)")
            $sourceFamilies.Add("Nikon Imaging Japan instruction manual")
        }
    }

    $sourceText = ($sources -join "; ")
    $sourceFamilyText = ($sourceFamilies -join "; ")
    $researchExists = "No"
    $researchState = "Not applicable; no research commitment"
    $modelFolder = "None (catalog only)"

    if ($researchRecords.ContainsKey($name)) {
        $folder = $researchRecords[$name]

        if (-not (Test-Path -LiteralPath (Join-Path $RepositoryRoot $folder))) {
            throw "Expected existing research folder is missing for $name`: $folder"
        }

        $researchExists = "Yes"
        $researchState = "See model research record"
        $modelFolder = "[$folder](../../$folder)"
    }

    $lines.Add(
        "| $name | $projectId | $canonical | $relationship | $distinction | $family | $sourceText | $sourceFamilyText | Cataloged | $researchExists | $researchState | $sourceChecked | $modelFolder |"
    )
}

$lines.Add("")
$lines.Add("## Catalog counts")
$lines.Add("")
$lines.Add("| Metric | Count |")
$lines.Add("|---|---:|")
$lines.Add("| Nikon product identities | $($allNames.Count) |")
$lines.Add("| Canonical COOLPIX models | $($canonicalNames.Count) |")
$lines.Add("| Download Center only | $downloadOnlyCount |")
$lines.Add("| Product History only | $historyOnlyCount |")
$lines.Add("| Supported by both source families | $bothCount |")
$lines.Add("| Approved variants | $($approvedVariants.Count) |")
$lines.Add("| Alternate historical identities | $($approvedHistoricalIdentities.Count) |")
$lines.Add("| NX Studio extracted identities | $($nxStudioExtraction.Names.Count) |")
$lines.Add("| FINAL ViewNX-i extracted identities | $($viewNxExtraction.Names.Count) |")
$lines.Add("| Nikon Europe USB matrix extracted identities | $($usbExtraction.Names.Count) |")
$lines.Add("| Nikon Europe power matrix extracted identities | $($powerExtraction.Names.Count) |")
$lines.Add("| Batch 2 distinct union identities | $($batch2Union.Count) |")
$lines.Add("| Batch 2 union overlap with original 216 baseline | $batch2OverlapCount |")
$lines.Add("| Existing identities receiving Batch 2 corroboration | $existingIdentityProvenanceCount |")
$lines.Add("")
$lines.Add("## Source scope")
$lines.Add("")
$lines.Add("This catalog combines independently established identities from the surveyed Nikon Download Center `Compact Digital Cameras` product index and Nikon Product History decade pages for 1990, 2000, and 2010. The Product History-only section is a catalog expansion; it does not claim complete historical COOLPIX coverage.")
$lines.Add("")
$lines.Add("Batch 2 source coverage is limited to source-specific parsers for the Nikon Imaging Japan NX Studio compatibility list, FINAL ViewNX-i compatibility list, Nikon Europe USB-cable compatibility matrix, and Nikon Europe battery/charger/AC-adapter compatibility matrix. The legacy Nikon manual page at [$legacyManualUrl]($legacyManualUrl) was surveyed but is mechanically unsuitable for reliable bulk COOLPIX enumeration and has no parser.")
$lines.Add("")
$lines.Add("Batch 2 provenance is identity-level and does not change canonical, variant, or alternate historical identity semantics. The unresolved Nikon support-table occurrences COOLPIX S225 and COOLPIX A1100 are not catalog identities and receive no registry rows.")
$lines.Add("")
$lines.Add("Canonical/variant relationships are restricted to the seven explicit Product/Spec-approved variant mappings in this generator. The 37 alternate historical identities are a separate explicit Product/Spec-approved mapping set; no prefix-based relationship inference is performed. Both exact identities remain catalog entries.")
$lines.Add("")
$lines.Add("The COOLPIX 910 / E910 identity relationship is supported by the Nikon Imaging Japan [E910 instruction manual](https://nij.nikon.com/cms/support/manual/coolpix/E910_%2810%2902.pdf); the manual itself is not stored in this repository.")
$lines.Add("")
$lines.Add("Catalog-only entries do not have model folders. Existing research records remain authoritative for model-specific research state, specifications, firmware records, findings, goals, and safety status.")
$lines.Add("")
$lines.Add("No Nikon firmware, manuals, images, archives, or other proprietary assets are stored by this catalog process. Preserve this boundary under D-12.")

$content = $lines -join [Environment]::NewLine

if ($DryRun) {
    Write-Output "Download Center identities: $($downloadRecords.Count)"
    Write-Output "Product History strict camera identities: $($historyRecords.Count)"
    Write-Output "Final Nikon product identities: $($allNames.Count)"
    Write-Output "Canonical COOLPIX models: $($canonicalNames.Count)"
    Write-Output "Download Center only: $downloadOnlyCount"
    Write-Output "Product History only: $historyOnlyCount"
    Write-Output "Supported by both: $bothCount"
    Write-Output "Approved variants: $($approvedVariants.Count)"
    Write-Output "Alternate historical identities: $($approvedHistoricalIdentities.Count)"
    Write-Output "NX Studio extracted identities: $($nxStudioExtraction.Names.Count)"
    Write-Output "FINAL ViewNX-i extracted identities: $($viewNxExtraction.Names.Count)"
    Write-Output "Nikon Europe USB matrix extracted identities: $($usbExtraction.Names.Count)"
    Write-Output "Nikon Europe power matrix extracted identities: $($powerExtraction.Names.Count)"
    Write-Output "Batch 2 distinct union identities: $($batch2Union.Count)"
    Write-Output "Batch 2 union overlap with original 216 baseline: $batch2OverlapCount"
    Write-Output "Existing identities receiving Batch 2 corroboration: $existingIdentityProvenanceCount"
    Write-Output "Batch 2 identities absent from original 216 baseline: $($batch2AbsentNames.Count)"
    Write-Output "Additional absent identities: $($batch2AbsentNames -join '; ')"
    Write-Output "Legacy manual page: mechanically unsupported; no parser"
    Write-Output "Would update: $RegistryPath"
    return
}

Set-Content -LiteralPath $RegistryPath -Value $content -Encoding utf8

Write-Output "Updated: $RegistryPath"
Write-Output "Download Center identities: $($downloadRecords.Count)"
Write-Output "Product History strict camera identities: $($historyRecords.Count)"
Write-Output "Final Nikon product identities: $($allNames.Count)"
Write-Output "Canonical COOLPIX models: $($canonicalNames.Count)"
Write-Output "Download Center only: $downloadOnlyCount"
Write-Output "Product History only: $historyOnlyCount"
Write-Output "Supported by both: $bothCount"
