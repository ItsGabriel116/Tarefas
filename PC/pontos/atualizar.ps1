param(
    [Parameter(Mandatory = $true)]
    [string]$ProjectDir
)

$ErrorActionPreference = 'Stop'
# Defesa adicional contra aspas literais no caminho (por exemplo, chamadas feitas
# por um launcher que encaminhe incorretamente uma barra invertida final).
$ProjectDir = $ProjectDir.Trim()
if ($ProjectDir.StartsWith('"')) { $ProjectDir = $ProjectDir.Substring(1) }
if ($ProjectDir.EndsWith('"')) { $ProjectDir = $ProjectDir.Substring(0, $ProjectDir.Length - 1) }
$ProjectDir = $ProjectDir.Trim()
if ([string]::IsNullOrWhiteSpace($ProjectDir)) {
    throw 'O caminho do projeto nao foi informado corretamente.'
}
$ProjectDir = [System.IO.Path]::GetFullPath($ProjectDir)
$downloads = Join-Path $env:USERPROFILE 'Downloads'

function Test-ListaTarefasEmExecucao {
    $processo = Get-Process -Name 'Lista de tarefas' -ErrorAction SilentlyContinue
    if ($processo) { return $true }

    # O programa abre esta porta local enquanto a instância está ativa, inclusive quando está na bandeja.
    $cliente = New-Object System.Net.Sockets.TcpClient
    try {
        $resultado = $cliente.BeginConnect('127.0.0.1', 8767, $null, $null)
        if (-not $resultado.AsyncWaitHandle.WaitOne(350)) { return $false }
        $cliente.EndConnect($resultado)
        return $true
    } catch {
        return $false
    } finally {
        $cliente.Close()
    }
}

# Le um MANIFESTO.txt (um caminho relativo por linha; linhas com # sao comentarios).
# Devolve $null quando o arquivo nao existe (pacotes antigos nao tinham manifesto).
function Read-Manifesto([string]$caminho) {
    if (-not (Test-Path -LiteralPath $caminho -PathType Leaf)) { return $null }
    $linhas = @(Get-Content -LiteralPath $caminho -Encoding UTF8)
    return @($linhas | ForEach-Object { "$_".Trim() } | Where-Object { $_ -ne '' -and -not $_.StartsWith('#') })
}

# Copia o CONTEUDO de uma pasta para dentro de outra, mesclando com o que ja existe.
# Copy-Item -Recurse de uma pasta para um destino que ja existe cria a pasta DENTRO dele (fontes\fontes),
# e por isso as subpastas (fontes, testes) nunca eram atualizadas de verdade.
function Copy-Pasta([string]$origem, [string]$destino) {
    if (-not (Test-Path -LiteralPath $destino -PathType Container)) {
        New-Item -ItemType Directory -Path $destino -Force | Out-Null
    }
    foreach ($filho in @(Get-ChildItem -LiteralPath $origem -Force)) {
        $alvo = Join-Path $destino $filho.Name
        if ($filho.PSIsContainer) {
            Copy-Pasta $filho.FullName $alvo
        } else {
            Copy-Item -LiteralPath $filho.FullName -Destination $alvo -Force
        }
    }
}

if (Test-ListaTarefasEmExecucao) {
    Write-Host 'A Lista de tarefas parece estar aberta.' -ForegroundColor Yellow
    Write-Host 'Feche a janela e o icone da bandeja, depois execute atualizar.bat novamente.'
    exit 2
}

if (-not (Test-Path -LiteralPath $downloads -PathType Container)) {
    Write-Host "A pasta Downloads nao foi encontrada: $downloads" -ForegroundColor Red
    exit 3
}

# Prioriza apenas arquivos -pc.zip para nunca aplicar por engano o pacote Android.
# Compara a versao numericamente conforme a regra de versionamento, usando a data como desempate.
$candidatos = @(Get-ChildItem -LiteralPath $downloads -File -Filter 'lista-de-tarefas-v*-pc.zip' |
    ForEach-Object {
        if ($_.BaseName -match '^lista-de-tarefas-v(?<versao>\d+(?:\.\d+){1,3})-pc$') {
            [PSCustomObject]@{
                Arquivo = $_
                Versao = [version]$Matches['versao']
                Modificado = $_.LastWriteTime
            }
        }
    })
$selecionado = $candidatos | Sort-Object -Property @{Expression = 'Versao'; Descending = $true}, @{Expression = 'Modificado'; Descending = $true} | Select-Object -First 1
$zip = if ($selecionado) { $selecionado.Arquivo } else { $null }

if (-not $zip) {
    Write-Host 'Nenhum ZIP de PC encontrado em Downloads.' -ForegroundColor Red
    Write-Host 'Coloque la um arquivo como lista-de-tarefas-v0.9.3-pc.zip e tente novamente.'
    exit 4
}

$temp = Join-Path $env:TEMP ('lista-tarefas-update-' + [Guid]::NewGuid().ToString('N'))
try {
    New-Item -ItemType Directory -Path $temp | Out-Null
    Write-Host "Pacote selecionado: $($zip.Name)"
    Write-Host 'Validando e extraindo os arquivos em pasta temporaria...'
    Expand-Archive -LiteralPath $zip.FullName -DestinationPath $temp -Force

    $items = @(Get-ChildItem -LiteralPath $temp -Force)
    $source = $temp
    if ($items.Count -eq 1 -and $items[0].PSIsContainer -and
        (Test-Path -LiteralPath (Join-Path $items[0].FullName 'main.py'))) {
        $source = $items[0].FullName
    }

    # Conferencia minima (vale tambem para pacotes antigos, que nao tinham manifesto).
    foreach ($required in @('main.py', 'app.py', 'atualizacao.bat')) {
        if (-not (Test-Path -LiteralPath (Join-Path $source $required) -PathType Leaf)) {
            throw "O ZIP nao parece ser um pacote valido do PC: falta $required."
        }
    }
    # Com manifesto, confere o pacote inteiro: tudo o que ele lista precisa estar no ZIP.
    $manifestoNovo = Read-Manifesto (Join-Path $source 'MANIFESTO.txt')
    if ($null -ne $manifestoNovo) {
        foreach ($rel in $manifestoNovo) {
            if (-not (Test-Path -LiteralPath (Join-Path $source $rel) -PathType Leaf)) {
                throw "O ZIP esta incompleto: falta $rel."
            }
        }
    }

    # Com MANIFESTO.sha256, confere o SHA-256 de cada arquivo: detecta ZIP corrompido ou alterado.
    # (Pacotes antigos nao tinham este arquivo; nesse caso so avisa e segue com a conferencia acima.)
    $arquivoHashes = Join-Path $source 'MANIFESTO.sha256'
    if (Test-Path -LiteralPath $arquivoHashes -PathType Leaf) {
        Write-Host 'Conferindo a integridade dos arquivos (SHA-256)...'
        $conferidos = 0
        $linhasHash = @(Get-Content -LiteralPath $arquivoHashes -Encoding UTF8)
        foreach ($linha in $linhasHash) {
            $texto = "$linha".Trim()
            if ($texto -eq '' -or $texto.StartsWith('#')) { continue }
            if ($texto -notmatch '^(?<hash>[0-9a-fA-F]{64})\s+\*?(?<rel>.+)$') {
                throw "O MANIFESTO.sha256 do ZIP esta ilegivel: $texto"
            }
            $rel = $Matches['rel'].Trim()
            $esperado = $Matches['hash'].ToLowerInvariant()
            $arquivoConferido = Join-Path $source ($rel -replace '/', '\')
            if (-not (Test-Path -LiteralPath $arquivoConferido -PathType Leaf)) {
                throw "O ZIP esta incompleto: falta $rel."
            }
            $real = (Get-FileHash -LiteralPath $arquivoConferido -Algorithm SHA256).Hash.ToLowerInvariant()
            if ($real -ne $esperado) {
                throw "O ZIP esta corrompido ou foi alterado: o arquivo $rel nao confere (SHA-256). Baixe o pacote de novo. Nada foi alterado no programa."
            }
            $conferidos++
        }
        if ($conferidos -eq 0) { throw 'O MANIFESTO.sha256 do ZIP esta vazio.' }
        Write-Host "Integridade conferida: $conferidos arquivos."
    } else {
        Write-Host 'Aviso: este pacote nao traz MANIFESTO.sha256; a integridade dos arquivos nao foi conferida.' -ForegroundColor Yellow
    }

    # A versao do nome do ZIP precisa bater com a que o pacote traz por dentro (versao.py).
    $versaoInterna = $null
    $arquivoVersao = Join-Path $source 'versao.py'
    if (Test-Path -LiteralPath $arquivoVersao -PathType Leaf) {
        $achado = Select-String -LiteralPath $arquivoVersao -Pattern 'VERSAO_PC\s*=\s*"([^"]+)"' | Select-Object -First 1
        if ($achado) { $versaoInterna = $achado.Matches[0].Groups[1].Value }
    }
    if ($versaoInterna -and $selecionado -and $versaoInterna -ne $selecionado.Versao.ToString()) {
        Write-Host "Aviso: o nome do ZIP diz v$($selecionado.Versao), mas o pacote traz a versao $versaoInterna." -ForegroundColor Yellow
    }

    if (-not (Test-Path -LiteralPath (Join-Path $ProjectDir 'main.py') -PathType Leaf)) {
        throw "A pasta de destino nao parece ser o projeto PC: $ProjectDir"
    }

    # Manifesto da versao instalada: precisa ser lido antes da copia, que o substitui pelo novo.
    $manifestoAntigo = Read-Manifesto (Join-Path $ProjectDir 'MANIFESTO.txt')

    # Mantem dados, imagens, logs, backups, ambiente de build e saida do executavel.
    $preservar = @('dados.json', 'dados.eventos.jsonl', 'imagens', 'log.txt', '.venv-build', 'dist', 'build', '__pycache__')
    $preservarRegex = '^(dados\.json\..*|dados\.eventos\.jsonl.*|dados\.antes-.*|dados\.json\.corrompido.*)$'
    $copiados = 0
    foreach ($item in @(Get-ChildItem -LiteralPath $source -Force)) {
        if ($preservar -contains $item.Name -or $item.Name -match $preservarRegex) { continue }
        $destino = Join-Path $ProjectDir $item.Name
        if ($item.PSIsContainer) {
            Copy-Pasta $item.FullName $destino
        } else {
            Copy-Item -LiteralPath $item.FullName -Destination $destino -Force
        }
        $copiados++
    }

    # Limpa pastas aninhadas (fontes\fontes, testes\testes) deixadas por atualizacoes antigas que tinham o defeito acima.
    foreach ($nome in @('fontes', 'testes')) {
        $aninhada = Join-Path (Join-Path $ProjectDir $nome) $nome
        if (Test-Path -LiteralPath $aninhada -PathType Container) {
            try {
                Remove-Item -LiteralPath $aninhada -Recurse -Force
                Write-Host "Removida pasta duplicada de atualizacao antiga: $nome\$nome"
            } catch {
                Write-Host "Aviso: nao foi possivel remover $nome\$nome ($($_.Exception.Message))" -ForegroundColor Yellow
            }
        }
    }

    # Apaga so o que a versao anterior trazia (segundo o manifesto dela) e a nova nao traz mais.
    # Nunca mexe em dados, imagens, logs, backups, .venv-build ou dist: eles nao estao em nenhum manifesto.
    $removidos = 0
    if ($null -ne $manifestoAntigo -and $null -ne $manifestoNovo) {
        $raizCompleta = $ProjectDir.TrimEnd('\', '/') + [System.IO.Path]::DirectorySeparatorChar
        foreach ($rel in $manifestoAntigo) {
            if ($manifestoNovo -contains $rel) { continue }
            try {
                $alvo = [System.IO.Path]::GetFullPath((Join-Path $ProjectDir $rel))
                if (-not $alvo.StartsWith($raizCompleta, [System.StringComparison]::OrdinalIgnoreCase)) { continue }
                if (Test-Path -LiteralPath $alvo -PathType Leaf) {
                    Remove-Item -LiteralPath $alvo -Force
                    Write-Host "Removido arquivo antigo: $rel"
                    $removidos++
                }
            } catch {
                Write-Host "Aviso: nao foi possivel remover $rel ($($_.Exception.Message))" -ForegroundColor Yellow
            }
        }
    } elseif ($null -eq $manifestoAntigo -and $null -ne $manifestoNovo) {
        Write-Host 'Primeira atualizacao com manifesto: arquivos antigos so serao removidos a partir da proxima.'
    }

    $textoVersao = if ($versaoInterna) { " para a versao $versaoInterna" } else { '' }
    $textoRemovidos = if ($removidos -gt 0) { ", $removidos arquivo(s) antigo(s) removido(s)" } else { '' }
    Write-Host "Codigo atualizado$textoVersao ($copiados itens$textoRemovidos). Dados persistentes preservados." -ForegroundColor Green
    Write-Host 'A compilacao sera iniciada agora; o programa sera aberto se a compilacao terminar com sucesso.'
} catch {
    Write-Host "Falha ao atualizar: $($_.Exception.Message)" -ForegroundColor Red
    exit 5
} finally {
    if (Test-Path -LiteralPath $temp) {
        Remove-Item -LiteralPath $temp -Recurse -Force -ErrorAction SilentlyContinue
    }
}

exit 0
