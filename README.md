# Clean Voice

VST3/CLAP-плагин шумоподавления голоса на нейросети [DeepFilterNet3](https://github.com/Rikorose/DeepFilterNet).
Убирает клавиатуру, фон, сетевой гул 50/60 Гц и хвост реверберации прямо в монтажке/DAW.
Windows x64 и macOS на Apple Silicon (включая M2). Модель встроена, Python для работы не нужен.

## Установка на Mac с Apple Silicon

1. Закрой монтажку и скачай [Clean Voice для Mac (.pkg)](https://github.com/fggtf24-cyber/clean-voice/releases/latest/download/CleanVoice-macOS-arm64.pkg).
2. Открой установщик и подтверди установку. У пакета нет подписи Developer ID и нотариального заверения Apple.
   Если macOS не может проверить разработчика, сверь файл с SHA-256 в [релизе](https://github.com/fggtf24-cyber/clean-voice/releases/latest).
   Для проверенного файла следуй [инструкции Apple](https://support.apple.com/ru-ru/102445).
3. Запусти программу в режиме Apple Silicon, без Rosetta. В Premiere Pro открой **Settings → Audio → Audio Plug-In Manager → Scan for Plug-Ins**.
   В DaVinci Resolve проверь **Preferences → System → Audio Plugins**, затем **Fairlight → Effects Library → Audio FX → VST**.
4. Добавь **Clean Voice** на голосовую дорожку. Для начала попробуй 48 кГц и буфер 1024 сэмпла. Если нужен меньший буфер, попробуй 512.
   Для монофонического голоса на стереодорожке кнопка **Link** снизит нагрузку, объединив левый и правый каналы.

Установщик кладёт плагины в `/Library/Audio/Plug-Ins/VST3/Clean Voice.vst3` и `/Library/Audio/Plug-Ins/CLAP/Clean Voice.clap`.
Язык и пресеты хранятся в `~/Library/Application Support/CleanVoice/settings.json`. Версия для Mac рассчитана на нативные VST3/CLAP-хосты arm64.

## Установка на Windows

Скачай `CleanVoice-X.Y.Z-setup.exe` со страницы [Releases](https://github.com/fggtf24-cyber/clean-voice/releases) и запусти.
Windows может показать «Неизвестный издатель» → «Подробнее» → «Выполнить в любом случае» (у установщика нет платной подписи).

Плагин ставится в `C:\Program Files\Common Files\VST3\Clean Voice.vst3` и `...\CLAP\Clean Voice.clap`.

## Обновления на обеих платформах

При первом открытии окна плагина за сеанс Clean Voice проверяет GitHub Releases в фоне.
Если версия новее, слева внизу появится **UPDATE TO vX**. Нажми кнопку, чтобы скачать установщик для своей системы.
Плагин проверит размер и SHA-256, затем откроет установщик. Сохрани проект и закрой монтажку перед установкой.
После обновления запусти её снова. Настройки и свои пресеты сохранятся.

### Как найти плагин в программах

- **Premiere Pro**: Edit → Preferences → Audio → *Audio Plug-in Manager* → *Scan for Plug-ins*. Эффект: Audio Effects → Clean Voice
  (в Audio Track Mixer он в категории VST3 → Restoration).
- **DaVinci Resolve (Fairlight)**: Preferences → System → Audio Plug-ins → путь `C:\Program Files\Common Files\VST3` → Scan.
  Затем Effects Library → Audio FX → VST.
- **Ableton Live**: Settings → Plug-Ins → включить *Use VST3 Plug-in System Folders* → *Rescan*.
- **OBS**: встроенный фильтр OBS понимает только VST2, VST3 он не видит.

### Стартовые настройки для голоса с клавиатурой

Пресет **Keyboard** (Strength 100 dB, Post-filter вкл.). Если голос звучит «подводно» — уменьши Strength до 20–30 dB.
Гудит сеть → **HUM: 50 Hz** (Европа/СНГ) или 60 Hz (США). Гулкая комната → **Dereverb** 40–60 %, ROOM = примерное время звучания комнаты.
**Delta** — послушать, что именно вырезается (если там слышен голос — убавь Strength).

## Параметры

| Параметр | Что делает |
|---|---|
| Strength | Максимальная глубина подавления, 0–100 dB (100 = без ограничения, 12 = мягко) |
| Mix | Сухой/обработанный сигнал |
| Dereverb / Room | Подавление хвоста реверберации / время реверберации комнаты (T60) |
| Output | Выходная громкость ±12 dB |
| Post-filter / PF AMT | Доп. подавление остатков шума / его сила |
| Delta | Слушать только вырезанное |
| Link (mono) | Стерео обрабатывается как моно (вдвое меньше CPU) |
| Hum | Вырезать сетевой фон 50/60 Гц: сам находит в паузах гармоники, где гул реально есть, и режет только их (до 24-й). На чистой записи ничего не трогает |
| Bypass | Стандартный bypass хоста (задержка сохраняется) |

Задержка 50 мс (при 48 кГц) сообщается хосту — компенсация задержки держит звук в синхроне с видео до сэмпла.
Нагрузка зависит от процессора, размера аудиобуфера и количества дорожек. При треске увеличь буфер.

## Сборка из исходников

На Mac нужны Xcode Command Line Tools и [Rust](https://rustup.rs) для `aarch64-apple-darwin`.

```sh
export MACOSX_DEPLOYMENT_TARGET=11.0
cargo xtask bundle clean_voice --release --locked --lib
bash installer/macos.sh
```

Для Windows нужны [Rust](https://rustup.rs) (`winget install Rustlang.Rustup`),
Visual Studio Build Tools с C++ (`winget install Microsoft.VisualStudio.2022.BuildTools --override "--passive --add Microsoft.VisualStudio.Workload.VCTools --includeRecommended"`),
для установщика — [Inno Setup 6](https://jrsoftware.org/isinfo.php) (`winget install JRSoftware.InnoSetup`).

```
cargo xtask bundle clean_voice --release     # -> target\bundled\Clean Voice.vst3 / .clap
install.cmd                                  # скопировать в системные папки (закрой DAW)
```

Полезное для разработки:

```
# GUI без DAW
cargo run --release --features standalone --bin standalone -- --backend dummy
# прогнать WAV через DSP-ядро плагина: in out [strength_dB] [hum_Hz] [pf_beta] [dereverb 0..1] [room_s]
cargo run --release --bin process_file -- in.wav out.wav 100 50
# офлайн-тест синхрона/качества против официального deep-filter CLI
cargo run --release --bin offline_test -- <deep-filter.exe> <clean.wav> <noise.wav> <out_dir>
```

Где что: `src/dsp.rs` — ядро (буферизация, ресемплинг, задержка), `src/dereverb.rs` — дереверб,
`src/lib.rs` — параметры и обвязка nih-plug, `src/editor.rs` — интерфейс, `src/update.rs` — проверка обновлений.

### Выпуск новой версии

1. Подними `version` в `Cargo.toml`, обнови `Cargo.lock` и опубликуй коммит на GitHub в ветке `main` или `macos-arm64`.
2. На Windows запусти `powershell -File release.ps1` с настроенным GitHub CLI.
   Скрипт сверит коммит с GitHub, проверит и соберёт Windows-версию.
   GitHub Actions на Apple Silicon соберёт и установит пакет, проверит подписи плагинов и обработку звука через VST3.
3. Скрипт дождётся успешной проверки того же коммита и опубликует оба установщика в одном GitHub Release.
   Постоянные ссылки для сайта и файлы с номерами версий для плагинов сохраняются.

### Проверка реального времени

`tests/realtime.py` загружает бинарник VST3, вызывает `process` в режиме realtime с заданным интервалом,
добавляет белый шум к речи и проверяет выход с учётом задержки. Требуются Python, NumPy и SoundFile.
В логе `over` показывает, сколько вызовов заняло больше времени, чем длится блок.
Это замер времени обработки внутри тестового хоста. Загрузка монтажки и работа звукового устройства в него не входят.

## Лицензия

GPL-3.0 (из-за VST3-биндингов nih-plug). DeepFilterNet — MIT/Apache-2.0.
