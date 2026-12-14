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

if ($historyRecords.Count -lt 1) {
    throw "No strict Nikon Product History camera identities were discovered."
}

$allNames = [System.Collections.Generic.HashSet[string]]::new(
    [System.StringComparer]::Ordinal
)
foreach ($name in $downloadRecords.Keys) { [void]$allNames.Add($name) }
foreach ($name in $historyRecords.Keys) { [void]$allNames.Add($name) }

$downloadOnlyCount = @($allNames | Where-Object { $downloadRecords.ContainsKey($_) -and -not $historyRecords.ContainsKey($_) }).Count
$historyOnlyCount = @($allNames | Where-Object { $historyRecords.ContainsKey($_) -and -not $downloadRecords.ContainsKey($_) }).Count
$bothCount = @($allNames | Where-Object { $downloadRecords.ContainsKey($_) -and $historyRecords.ContainsKey($_) }).Count

$approvedVariants = @{
    "COOLPIX S7c" = [PSCustomObject]@{ Canonical = "COOLPIX S7"; Distinction = "Wireless / COOLPIX CONNECT variant" }
    "COOLPIX S50c" = [PSCustomObject]@{ Canonical = "COOLPIX S50"; Distinction = "Wireless / COOLPIX CONNECT variant; other documented configuration differences are preserved outside this catalog only" }
    "COOLPIX S51c" = [PSCustomObject]@{ Canonical = "COOLPIX S51"; Distinction = "Wireless / my Picturetown variant" }
    "COOLPIX S52c" = [PSCustomObject]@{ Canonical = "COOLPIX S52"; Distinction = "Wireless / my Picturetown variant" }
    "COOLPIX S610c" = [PSCustomObject]@{ Canonical = "COOLPIX S610"; Distinction = "Wireless / WPS / my Picturetown variant" }
    "COOLPIX AW100s" = [PSCustomObject]@{ Canonical = "COOLPIX AW100"; Distinction = "Regional/configuration variant; exact substantive difference remains unresolved" }
    "COOLPIX AW110s" = [PSCustomObject]@{ Canonical = "COOLPIX AW110"; Distinction = "Regional/configuration variant; Nikon explicitly documents lack of POI information and world map relative to COOLPIX AW110" }
}

$canonicalNames = [System.Collections.Generic.HashSet[string]]::new(
    [System.StringComparer]::Ordinal
)

foreach ($name in $allNames) {
    if ($approvedVariants.ContainsKey($name)) {
        [void]$canonicalNames.Add($approvedVariants[$name].Canonical)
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
$lines.Add("| Approved canonical/variant relationships | $($approvedVariants.Count) |")
$lines.Add("")
$lines.Add("## Source scope")
$lines.Add("")
$lines.Add("This catalog combines independently established identities from the surveyed Nikon Download Center `Compact Digital Cameras` product index and Nikon Product History decade pages for 1990, 2000, and 2010. The Product History-only section is a catalog expansion; it does not claim complete historical COOLPIX coverage.")
$lines.Add("")
$lines.Add("Canonical/variant relationships are restricted to the seven explicit Product/Spec-approved mappings in this generator. A variant is not an alias: both exact Nikon product identities remain catalog entries.")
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
    Write-Output "Approved canonical/variant relationships: $($approvedVariants.Count)"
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
