<?php
// Einfügeseite für LootScale: nimmt einen Itemtext an und gibt ihn genau einmal an das Programm mit demselben Code weiter.
// Gespeichert wird nur der Itemtext, höchstens bis zum Abholen. Keine IP-Adresse, kein Konto, kein Klartext-Code.
declare(strict_types=1);
ini_set('display_errors', '0');
header('Content-Type: application/json; charset=utf-8');
header('Cache-Control: no-store');
header('X-Robots-Tag: noindex');
const DA = 15;          // so viele Sekunden nach der letzten Nachfrage gilt das Programm als verbunden
const FRISCH = 30;      // ältere Texte werden nicht mehr ausgeliefert
const ALT = 600;        // unbenutzte Fächer verschwinden
const PLATZ = 500;      // mehr Programme gleichzeitig nimmt die Seite nicht an
const SCHUTZ = "<?php exit; ?>\n";

function ende(int $status, array $d): never
{
    http_response_code($status);
    exit(json_encode($d, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES));
}

if ($_SERVER['REQUEST_METHOD'] !== 'POST') {
    ende(405, ['error' => 'post']);
}
$roh = (string) file_get_contents('php://input', false, null, 0, 12001);
$e = strlen($roh) <= 12000 ? json_decode($roh, true) : null;
$code = is_array($e) ? ($e['code'] ?? null) : null;
if (!is_string($code) || !preg_match('/^[A-HJKMNP-Z2-9]{8}$/D', $code)) {
    ende(400, ['error' => 'code']);
}
$ordner = __DIR__ . '/faecher';
if (!is_dir($ordner)) {
    @mkdir($ordner, 0700);
    @file_put_contents($ordner . '/.htaccess', "Require all denied\n");
}
$jetzt = time();
if (random_int(1, 40) === 1) {
    foreach (glob($ordner . '/*.php') ?: [] as $f) {
        if ($jetzt - (int) @filemtime($f) > ALT) {
            @unlink($f);
        }
    }
}
$datei = $ordner . '/' . hash('sha256', $code) . '.php';
$holt = ($e['get'] ?? null) === 1;
if (!is_file($datei)) {
    if (!$holt) {
        ende(200, ['ok' => false, 'error' => 'offline']);
    }
    if (count(glob($ordner . '/*.php') ?: []) >= PLATZ) {
        ende(503, ['error' => 'full']);
    }
}
$h = @fopen($datei, $holt ? 'c+' : 'r+');
if (!$h || !flock($h, LOCK_EX)) {
    ende(503, ['error' => 'busy']);
}
$d = json_decode(substr((string) stream_get_contents($h), strlen(SCHUTZ)), true) ?: [];
$da = $jetzt - (int) ($d['seen'] ?? 0) <= DA;
$antwort = ['ok' => true];
if ($holt) {                                    // Programm: Text abholen, danach ist er hier gelöscht
    if (isset($d['text']) && $jetzt - (int) $d['at'] <= FRISCH) {
        $antwort['text'] = $d['text'];
    }
    $d = ['seen' => $jetzt];
} elseif (!$da) {
    unset($d['text'], $d['at']);
    $antwort = ['ok' => false, 'error' => 'offline'];
} elseif (isset($e['text'])) {                  // Seite: nur kopierte Items, sonst nichts
    $t = $e['text'];
    if (!is_string($t) || strlen($t) > 8000 || !preg_match('/^\s*(Item Class|Gegenstandsklasse): /', $t)) {
        $antwort = ['ok' => false, 'error' => 'item'];
    } else {
        $d['text'] = $t;
        $d['at'] = $jetzt;
    }
}
$neu = SCHUTZ . json_encode($d, JSON_INVALID_UTF8_SUBSTITUTE);
rewind($h);
fwrite($h, $neu);
ftruncate($h, strlen($neu));
fflush($h);
flock($h, LOCK_UN);
fclose($h);
ende(200, $antwort);
