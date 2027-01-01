<?php
// Antwort für den Update-Hinweis im LootScale (PoE2 Price Checker): neueste Version aus diesem Ordner und Neuigkeiten aus news.json.
declare(strict_types=1);
ini_set('display_errors', '0');
header('Content-Type: application/json; charset=utf-8');
header('Cache-Control: no-cache');
header('X-Robots-Tag: noindex');
$d = require __DIR__ . '/version.php';
if (!$d) {
    http_response_code(404);
    exit('{}');
}
$n = json_decode((string) @file_get_contents(__DIR__ . '/news.json'), true);
$n = array_filter(is_array($n) ? $n : [], fn($x) => version_compare((string) ($x['version'] ?? '999'), $d['version'], '<='));
echo json_encode(['version' => $d['version'], 'file' => $d['datei'], 'size' => $d['bytes'], 'sha256' => $d['sha256'],
    'notes' => array_slice(array_values($n), 0, 15)], JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
