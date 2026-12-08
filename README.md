# Эсэргүүцэл таних (4 цагираг)

## Файлууд
| Файл | Үүрэг |
|---|---|
| `resistor_vision.py` | Таних гол код (хуучин `read_bands.py`, `detect_resistors.py`-г орлоно) |
| `pipeline.py` | Нэг зургаас бүгдийг таньж, тоолж, Excel-д бүртгэнэ |
| `live_camera.py` | Notebook камераар нэг нэгээр нь таних |
| `neural.p[requirements.txt](requirements.txt)y`, `resistor_net.npz` | Сургасан нейрон сүлжээ (гараар сургах шаардлагагүй) |
| `ma[resistor_codes.py](resistor_codes.py)ke_dataset.py`, `excel_log.py` | Excel: нэр, өнгөний код, зураг, өдрийн баганууд |
| `index.html`, `app.js`, `web.py` | Вэбсайт (дээрх Python кодыг хөтөч дотор ажиллуулна) |

## Компьютер дээр (шинэ, хоосон хавтсанд)
    pip install -r requirements.txt
    python kaggle_download.py barrettotte/resistors
    python make_dataset.py
    python pipeline.py zurag.jpg
    python live_camera.py
    python xlsm_to_csv.py

`.xlsm` ашиглах бол Excel-ээс `data/resistor_dataset.xlsm` нэрээр хадгална. Бичихийн өмнө Excel-ээ хаана.

## Камераар таних
1. `python live_camera.py`
2. Эсэргүүцлийг утсаар нь барина. Биеийг шар хүрээний дотор бараг дүүргэж (үзүүрт бага зайтай), хэвтээ барина.
3. Хариу гарахгүй бол бага зэрэг холдуулж, гэрэл нэмнэ. Хуруу цагирагийг халхлахгүй.

## GitHub дээр вэбсайт болгох
1. github.com > New repository > `resistor` > **Public**.
2. "uploading an existing file" дарж энэ хавтасны **бүх файлыг** чирж оруулаад Commit.
3. Settings > Pages > Source: **Deploy from a branch**, Branch: **main**, `/ (root)` > Save.
4. 1-2 минутын дараа: `https://<хэрэглэгчийн-нэр>.github.io/resistor/`

`resistor_net.npz` заавал орсон байх ёстой. `kaggle.json`-оо хэзээ ч GitHub руу бүү оруул.

## Загварын тухай
Жижиг эргэлтэт нейрон сүлжээ (CNN). Багана бүрийн цагирагийн өнгийг тодорхойлно.
Янз бүрийн гэрэл, бүдгэрэлт, их биеийн өнгөтэй ~650,000 зохиомол зургаар сургасан.
Шинэ зохиомол зураг дээр: зөв ~83%, буруу ~7%, "мэдэхгүй" ~10%.
Бодит зургаар зөвхөн нэг камерын кадр дээр шалгасан тул бодит нарийвчлал тодорхойгүй.

## Зураг дарах дүрэм
- Цагаан цаас, жигд гэрэл, flash-гүй.
- Эсэргүүцлүүд хоорондоо хүрэхгүй, давхцахгүй.
- Биеийн урт зурагт дор хаяж 70 пиксель (150-аас дээш бол сайн). Олон бол хэд хуваан дарна.

## Хязгаарлалт
- Зөвхөн 4 цагираг, E24 утгууд.
- Хариу бүрийг эхэндээ мультиметрээр тулгаж шалгана.
