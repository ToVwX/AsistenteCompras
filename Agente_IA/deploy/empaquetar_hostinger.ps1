<#
.SYNOPSIS
  Prepara la interfaz de CompraTech para subirla a Hostinger (hosting compartido, carpeta public_html).

.DESCRIPTION
  Hostinger compartido solo sirve archivos estaticos (HTML, CSS, JS). El API de FastAPI con los
  agentes debe estar en otro lado con HTTPS (Cloud Run o un VPS); esta interfaz lo llama por -ApiUrl.

  Genera dist/hostinger/ y dist/compratech-hostinger.zip con:
    index.html, config.js, .htaccess y la carpeta static/ (app.js, styles.css, imagenes...).
  Sube el contenido del zip a public_html (Administrador de archivos -> Subir -> Extraer).

  config.js solo lleva datos publicos (URL del API y clave anon de Supabase). Las claves
  secretas (Groq, ElevenLabs, service_role) se quedan en el servidor del API.

.EXAMPLE
  .\deploy\empaquetar_hostinger.ps1 -ApiUrl https://compratech-api-xxxx.a.run.app -SupabaseUrl https://xxxx.supabase.co -SupabaseAnonKey eyJ... -TtsEnabled
#>
param(
    [Parameter(Mandatory = $true)][string]$ApiUrl,
    [string]$SupabaseUrl = "",
    [string]$SupabaseAnonKey = "",
    [string]$Planner = "bfs",
    [switch]$AuthRequired,
    # Activalo solo si el API tiene ELEVENLABS_API_KEY configurada.
    [switch]$TtsEnabled
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$frontend = Join-Path $root "frontend"
$dist = Join-Path $root "dist"
$out = Join-Path $dist "hostinger"
$zip = Join-Path $dist "compratech-hostinger.zip"

$ApiUrl = $ApiUrl.Trim().TrimEnd("/")
if ($ApiUrl -notmatch "^https://") {
    throw "La URL del API debe empezar con https:// (Hostinger sirve la pagina con HTTPS y el navegador bloquea llamadas http)."
}

if (Test-Path $out) { Remove-Item $out -Recurse -Force }
New-Item -ItemType Directory -Force (Join-Path $out "static") | Out-Null

# index.html en la raiz; el resto en static/, igual que lo sirve FastAPI (/static/...).
Copy-Item (Join-Path $frontend "index.html") $out
Get-ChildItem $frontend -File | Where-Object { $_.Name -ne "index.html" } |
    Copy-Item -Destination (Join-Path $out "static")

$config = [ordered]@{
    apiBaseUrl      = $ApiUrl
    supabaseUrl     = $SupabaseUrl.Trim()
    supabaseAnonKey = $SupabaseAnonKey.Trim()
    authRequired    = [bool]$AuthRequired
    planner         = $Planner.Trim().ToLower()
    ttsEnabled      = [bool]$TtsEnabled
}
$configJs = "window.COMPRATECH_CONFIG = $($config | ConvertTo-Json -Compress);`n"
[System.IO.File]::WriteAllText((Join-Path $out "config.js"), $configJs, (New-Object System.Text.UTF8Encoding $false))

$htaccess = @'
# CompraTech en Hostinger (Apache / LiteSpeed)
Options -Indexes
DirectoryIndex index.html

# Fuerza HTTPS
RewriteEngine On
RewriteCond %{HTTPS} !=on
RewriteRule ^ https://%{HTTP_HOST}%{REQUEST_URI} [L,R=301]

# Los modulos ES necesitan el tipo correcto
AddType text/javascript .js

<IfModule mod_headers.c>
  # Archivos de static/ se guardan una semana; al cambiarlos se sube el ?v= en index.html
  <FilesMatch "\.(css|js|png|jpg|svg|webp)$">
    Header set Cache-Control "public, max-age=604800"
  </FilesMatch>
  # index.html y config.js siempre frescos (va despues para ganarle a la regla de .js)
  <FilesMatch "^(config\.js|index\.html)$">
    Header set Cache-Control "no-store"
  </FilesMatch>
  Header set X-Content-Type-Options "nosniff"
  Header set Referrer-Policy "strict-origin-when-cross-origin"
</IfModule>
'@
[System.IO.File]::WriteAllText((Join-Path $out ".htaccess"), $htaccess.Replace("`r`n", "`n"), (New-Object System.Text.UTF8Encoding $false))

if (Test-Path $zip) { Remove-Item $zip -Force }
# Zip armado a mano: incluye .htaccess y usa "/" en las rutas. PowerShell 5.1 escribe "\" y el
# extractor de Hostinger (Linux) crearia archivos llamados "static\app.js" en vez de la carpeta.
Add-Type -AssemblyName System.IO.Compression, System.IO.Compression.FileSystem
$archive = [System.IO.Compression.ZipFile]::Open($zip, [System.IO.Compression.ZipArchiveMode]::Create)
try {
    Get-ChildItem $out -Recurse -File -Force | ForEach-Object {
        $entry = $_.FullName.Substring($out.Length + 1).Replace("\", "/")
        [System.IO.Compression.ZipFileExtensions]::CreateEntryFromFile($archive, $_.FullName, $entry) | Out-Null
    }
} finally {
    $archive.Dispose()
}

Write-Host "Listo:"
Write-Host "  Carpeta: $out"
Write-Host "  Zip:     $zip"
Write-Host ""
Write-Host "Siguientes pasos (ver deploy/HOSTINGER.md):"
Write-Host "  1. Hostinger -> Administrador de archivos -> public_html -> Subir el zip -> Extraer."
Write-Host "  2. En el API agrega tu dominio a CORS_ORIGINS (ej. https://tudominio.com)."
if ($SupabaseUrl) {
    Write-Host "  3. Supabase -> Authentication -> URL Configuration: agrega https://tudominio.com."
}
