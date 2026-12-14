param(
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"

$RepositoryRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$RegistryPath = Join-Path $RepositoryRoot "docs\standards\model-registry.md"
$ProductXmlUrl = "https://downloadcenter.nikonimglib.com/en/0/product_data.xml"
$DownloadCenterBase = "https://downloadcenter.nikonimglib.com"

$response = Invoke-WebRequest -Uri $ProductXmlUrl -UseBasicParsing

if ($response.StatusCode -ne 200) {
    throw "Nikon Download Center product index returned HTTP $($response.StatusCode)."
}

$xml = [xml]$response.Content

$compactCategory = @(
    $xml.products.category |
        Where-Object { $_.name -eq "Compact Digital Cameras" }
)

if ($compactCategory.Count -ne 1) {
    throw "Expected exactly one Nikon Compact Digital Cameras category; found $($compactCategory.Count)."
}

$models = @(
    foreach ($familyCategory in $compactCategory[0].category) {
        foreach ($product in $familyCategory.product) {
            [PSCustomObject]@{
                Name   = [string]$product.name
                Family = [string]$familyCategory.name
                Href   = [string]$product.href
            }
        }
    }
)

if ($models.Count -lt 1) {
    throw "No Nikon Compact Digital Cameras records were discovered."
}

$duplicates = @(
    $models |
        Group-Object Name |
        Where-Object Count -gt 1
)

if ($duplicates.Count -gt 0) {
    $names = ($duplicates.Name -join ", ")
    throw "Duplicate Nikon product identities detected: $names"
}
# Current research records are discovered from the repository rather than
# inferred from catalog discovery. The first line of each model README is the
# existing Nikon model identity; the directory remains the research-record path.
# existing Nikon model identity; the directory remains the research-record path.
$researchRecords = @{}

$modelsRoot = Join-Path $RepositoryRoot "models"

if (Test-Path -LiteralPath $modelsRoot) {
    foreach ($directory in (Get-ChildItem -LiteralPath $modelsRoot -Directory)) {
        $readme = Join-Path $directory.FullName "README.md"

        if (-not (Test-Path -LiteralPath $readme)) {
            throw "Existing model directory has no README.md: $($directory.FullName)"
        }

        $identity = (Get-Content -LiteralPath $readme -TotalCount 1).Trim()
        $identity = $identity -replace '^#\s+', ''

        if ([string]::IsNullOrWhiteSpace($identity)) {
            throw "Existing model README has no first-line identity: $readme"
        }

        if ($identity -notmatch '^Nikon COOLPIX .+') {
            throw "Unexpected existing model identity in $readme`: $identity"
        }

        $catalogIdentity = $identity -replace '^Nikon ', ''

        if ($researchRecords.ContainsKey($catalogIdentity)) {
            throw "Duplicate research-record identity: $catalogIdentity"
        }

        $relativeFolder = "models/$($directory.Name)/"
        $researchRecords[$catalogIdentity] = $relativeFolder
    }
}
$sourceChecked = Get-Date -Format "yyyy-MM-dd"

$lines = [System.Collections.Generic.List[string]]::new()

$lines.Add("# Model registry")
$lines.Add("")
$lines.Add("This registry catalogs COOLPIX models independently identified from surveyed authoritative Nikon sources. Cataloging a model does not mean that the project has committed to researching it. Under D-12, a model folder is created only after a research commitment and completion of the applicable intake process.")
$lines.Add("")
$lines.Add("| Exact Nikon name | Model identifier | Regional variants | Family | Authoritative source | Source family | Catalog state | Research record exists | Research state | Sources last checked | Model folder |")
$lines.Add("|---|---|---|---|---|---|---|---|---|---|---|")

foreach ($model in ($models | Sort-Object Name)) {
    $sourceUrl = $DownloadCenterBase + $model.Href
    $sourceLink = $sourceUrl
    $modelId = ($model.Name -replace "^COOLPIX\s+", "").ToLowerInvariant()

    $researchExists = "No"
    $researchState = "Not applicable; no research commitment"
    $modelFolder = "None (catalog only)"

    if ($researchRecords.ContainsKey($model.Name)) {
        $folder = $researchRecords[$model.Name]

        if (-not (Test-Path -LiteralPath (Join-Path $RepositoryRoot $folder))) {
            throw "Expected existing research folder is missing for $($model.Name): $folder"
        }

        $researchExists = "Yes"
        $researchState = "See model research record"
        $modelFolder = "[$folder](../../$folder)"
    }

    $lines.Add(
        "| $($model.Name) | $modelId | UNKNOWN | $($model.Family) | $sourceLink | Nikon Download Center product index | Cataloged | $researchExists | $researchState | $sourceChecked | $modelFolder |"
    )
}

$lines.Add("")
$lines.Add("## Source scope")
$lines.Add("")
$lines.Add("This catalog includes models independently identified from the surveyed Nikon Download Center `Compact Digital Cameras` product index. It does not claim complete historical COOLPIX coverage.")
$lines.Add("")
$lines.Add("Catalog-only entries do not have model folders. Existing research records remain authoritative for model-specific research state, specifications, firmware records, findings, goals, and safety status.")
$lines.Add("")
$lines.Add("No Nikon firmware, manuals, images, archives, or other proprietary assets are stored by this catalog process.")

$content = $lines -join [Environment]::NewLine

if ($DryRun) {
    Write-Output "Validated $($models.Count) distinct Nikon Compact Digital Cameras records."
    Write-Output "Would update: $RegistryPath"
    Write-Output ""
    Write-Output "Representative generated rows:"
    $previewNames = @("COOLPIX A", "COOLPIX P500", "COOLPIX P510", "COOLPIX P520", "COOLPIX S6300", "COOLPIX P1100", "COOLPIX W300")
    foreach ($previewName in $previewNames) {
        $prefix = "| $previewName |"
        $lines | Where-Object { $_.StartsWith($prefix) } | Write-Output
    }
    return
}

Set-Content -LiteralPath $RegistryPath -Value $content -Encoding utf8

Write-Output "Updated: $RegistryPath"
Write-Output "Cataloged $($models.Count) distinct Nikon Compact Digital Cameras records."
