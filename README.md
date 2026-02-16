# System Agent

Bu proje, Google Gemini API kullanarak bilgisayarınızı (Windows) doğal dil komutlarıyla kontrol etmenizi sağlayan bir Python ajanıdır.

## 🚀 Özellikler

*   **Programları Listeleme:** Bilgisayardaki yüklü programları listeler (`list_installed_programs`).
*   **Dosya Yönetimi:** Dosyaları listeleme, yeniden adlandırma, klasör oluşturma ve taşıma (`list_directory`, `rename_item`, `create_folder`, `move_file`).
*   **Akıllı Yol Çözümleme:** `Masaüstü` veya `Desktop` gibi ifadeleri otomatik algılar ve doğru yolları kullanır.
*   **Hata Yönetimi:** API limitlerine (429) karşı otomatik yeniden deneme (retry) mekanizması içerir.

## 🛠️ Kurulum

Gerekli kütüphaneyi yükleyin:

```bash
pip install google-genai
```

## ▶️ Çalıştırma

Terminalde aşağıdaki komutu çalıştırın:

```bash
python system_agent.py
```

## ⚠️ Önemli Notlar

1.  **Model Seçimi:** Varsayılan olarak `gemini-3-pro-preview` tanımlıdır.
    *   Eğer "429 Rate Limit" hatası alırsanız veya daha hızlı yanıt isterseniz, kodu açıp `MODEL_ID` satırını `gemini-2.0-flash` olarak değiştirebilirsiniz.
2.  **API Anahtarı:** `API_KEY` değişkeni kodun içinde tanımlıdır. Kendi anahtarınızı kullandığınızdan emin olun.

## 📂 Dosya Yapısı

*   `system_agent.py`: Ana Python scripti.
*   `README.md`: Bu dosya.
