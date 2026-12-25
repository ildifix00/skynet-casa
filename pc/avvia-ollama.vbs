' Avvia il server Ollama per Skynet, senza finestra e raggiungibile dalla rete (firewall: solo Raspberry).
Set sh = CreateObject("WScript.Shell")
sh.Environment("PROCESS")("OLLAMA_HOST") = "0.0.0.0:11434"
' Cartella dei modelli scelta in config.json. Le altre due voci riducono la memoria video usata.
sh.Environment("PROCESS")("OLLAMA_MODELS") = "@@CARTELLA_OLLAMA@@"
sh.Environment("PROCESS")("OLLAMA_FLASH_ATTENTION") = "1"
sh.Environment("PROCESS")("OLLAMA_KV_CACHE_TYPE") = "q8_0"
sh.Environment("PROCESS")("OLLAMA_MAX_LOADED_MODELS") = "1"
sh.Environment("PROCESS")("OLLAMA_NUM_PARALLEL") = "1"
sh.Run """" & sh.ExpandEnvironmentStrings("%LOCALAPPDATA%") & "\Programs\Ollama\ollama.exe"" serve", 0, False
