# Закупка оборудования для первого стенда

Основной список ниже зафиксирован 31 августа 2026 года. После покупки конструкция была повторно сверена с официальными распиновками и спецификациями; окончательная безопасная докупка приведена в отдельной таблице в конце файла.

| Компонент | Количество | Цена за единицу | Сумма | Где купить | Примечание |
|---|---:|---:|---:|---|---|
| ESP32-DevKitC-32D, оригинал Espressif | 2 | 2 756 ₽ | 5 512 ₽ | [ТМ Электроникс](https://tmelectronics.ru/product/ESP32-DEVKITC-32D/) | Розничная цена за 1 шт.; 1 838 ₽ действует только для партии от 252 шт. |
| Sensirion SCD30 на плате | 2 | 3 055 ₽ | 6 110 ₽ | [Яндекс Маркет, Интерактив Лаб](https://m.integration.vs.market.yandex.net/card/datchik-scd30/6121473418) | Цена с Яндекс Пэй; обычная цена в карточке — 4 776 ₽. Проверить маркировку Sensirion и возврат при получении. |
| Sensirion SHT85 | 2 | 2 231 ₽ | 4 462 ₽ | [ЧИПТЭК](https://chip-tech.ru/product/sht85/) | Это готовый сменный 4-контактный pin-type модуль с защитной мембраной, а не голый SMD-чип. |
| PN532 NFC/RFID V3 | 1 | 750 ₽ | 750 ₽ | [Амперкот](https://amperkot.ru/products/modul_pn532_nfc_rfid_chtenie_zapis/25058828.html) | UART, SPI и I²C; карта уже есть в комплекте. |
| Водонепроницаемые NFC-метки, комплект 6 шт. | 1 | 155 ₽ | 155 ₽ | [Амперкот](https://amperkot.ru/spb/catalog/vodonepronitsaemaya_nfcmetka_1356_mgts__6_shtuk-40009265.html) | Вместо пяти отдельных меток; частота 13,56 МГц. |
| Вентилятор GDSTIME GDA1225, 12 В, 120 мм | 1 | 420 ₽ | 420 ₽ | [Амперкот](https://amperkot.ru/products/ventilyator_gdstime_gda1225_dlya_korpusa_12v_120x120x25_mm/41225169.html) | Для безопасной имитации вентиляции. |
| Сетевой адаптер 12 В, 3 А с защитой | 1 | 610 ₽ | 610 ₽ | [Амперкот](https://amperkot.ru/products/setevoy_adapter_12v_3a_s_zaschitoy/42737299.html) | В карточке китайская вилка — понадобится переходник либо замена сетевого шнура. |
| MOSFET-модуль A47B, до 24 В / 5 А | 1 | 50 ₽ | 50 ₽ | [Амперкот](https://amperkot.ru/products/modul_mosfet_a47b_mos_24v_5a/23874961.html) | Подходит для ШИМ-управления выбранным вентилятором 0,15 А. |
| INA219, I²C | 1 | 140 ₽ | 140 ₽ | [Амперкот](https://amperkot.ru/products/datchik_silyi_toka_i_napryazheniya_ina219_i2c/39163404.html) | Контроль тока и факта работы вентилятора. |
| Адаптер 5 В, 2,5 А с Micro-USB | 2 | 460 ₽ | 920 ₽ | [Амперкот](https://amperkot.ru/products/setevoy_adapter_100240v__5v_25a_s_kabelem_usb__micro_usb_s_knopkoy_vklyucheniya_vyiklyucheniya/24358437.html) | Чуть мощнее требуемых 2 А; кабель уже в комплекте. |
| Корпус GAINTA PL2943BK, IP65 | 2 | 648,41 ₽ | 1 296,82 ₽ | [СИЛ Электрикс](https://silelektrix.ru/catalog/ustanovochnye_izdeliya/korpusa_dlya_rea/pl2943bk_140x100x30_gainta/) | Минимальная отгрузка — 2 шт., что совпадает с нашей потребностью. |
| Кабельный ввод PG9, IP68 | 2 | 420 ₽ | 840 ₽ | [Амперкот](https://amperkot.ru/products/vodonepronitsaemyiy_kabelnyiy_vvod_pg9_nikelirovannaya_med_48_mm_udlinyonnyiy/41128245.html) | По одному гермовводу на корпус. |
| Клеммная колодка KF235, 10 контактов | 2 | 65 ₽ | 130 ₽ | [Амперкот](https://amperkot.ru/products/klemmnaya_kolodka_kf235_s_pruzhinnyim_zazhimom_dlya_payki_na_platu_10_kontaktov/39996644.html) | По одной на каждый узел. |
| Трёхжильный силиконовый кабель 3×0,5 мм² | 4 м | 130 ₽/м | 520 ₽ | [Амперкот](https://amperkot.ru/spb/catalog/trehzhilnyiy_silovoy_kabel_v_silikonovoy_izolyatsii_3h05_mm2_1_metr_na_otrez-41260858.html) | Стартовый запас по 2 м на каждый узел. |
| Изолированный Waveshare USB–RS485, 2 канала | 1 | 1 890 ₽ | 1 890 ₽ | [Амперкот](https://amperkot.ru/products/preobrazovatel_promyishlennogo_urovnya_waveshare_usb__rs485__2_kanala_izolirovannyiy_ft2232hl_din/41169171.html) | Гальваническая развязка, DIN-крепление, защита линии. |

**Расчётный итог: 31 553,82 ₽ без доставки.** Практический бюджет на оплату — **36 000–38 000 ₽**, чтобы покрыть изменение цен, переходник для блока питания, крепёж и доставку из нескольких магазинов.


## Окончательная докупка после проверки конструкции

Цены и московское наличие проверены 2 сентября 2026 года на одном сайте — «Амперкот». Доставка в расчёт не включена.

| Что докупить | Количество | Цена | Сумма | Ссылка | Зачем |
|---|---:|---:|---:|---|---|
| Мультиметр Victor VC890C+ | 1 | 3 020 ₽ | 3 020 ₽ | [Амперкот](https://amperkot.ru/msk/catalog/multimetr_victor_vc890c_podsvetka-24346554.html) | Проверка 3,3/5/12 В, полярности и коротких замыканий |
| Держатель предохранителя BLX-A 5×20 мм | 1 | 15 ₽ | 15 ₽ | [Амперкот](https://amperkot.ru/msk/catalog/derzhatel_predohranitelya_blxa_5h20mm_s_prozrachnoy_kryishkoy_dlya_ustanovki_na_platu-41260323.html) | Защита 12-вольтовой ветви вентилятора |
| Стеклянный предохранитель 1 А 5×20 мм | 3 | 4 ₽ | 12 ₽ | [Амперкот](https://amperkot.ru/msk/catalog/predohranitel_steklyannyiy_1a_5x20_mm_1_sht-41233866.html) | Один рабочий и два запасных |
| Двусторонняя макетная плата 7×9 см | 2 | 65 ₽ | 130 ₽ | [Амперкот](https://amperkot.ru/msk/catalog/pcb_maketnaya_plata_dlya_payki_dvustoronnyaya_7x9sm-23875062.html) | Крепление держателя, резисторов и низковольтных соединений |
| Dupont мама–мама, 40 шт., 20 см | 1 | 90 ₽ | 90 ₽ | [Амперкот](https://amperkot.ru/msk/catalog/soedinitelnyie_provoda_dupont__mamamama_40sht_raznotsvetnyie_20_sm-23813291.html) | Подключение модулей с штырями |
| Dupont папа–мама, 40 шт., 20 см | 1 | 90 ₽ | 90 ₽ | [Амперкот](https://amperkot.ru/msk/catalog/soedinitelnyie_provoda_dupont__papamama_40sht_raznotsvetnyie_20_sm-23869709.html) | Подключение макетной платы и модулей |
| Резисторы 4,7 кОм, 1/4 Вт, 10 шт. | 1 | 20 ₽ | 20 ₽ | [Амперкот](https://amperkot.ru/msk/catalog/rezistor_47k__10_sht_1_4w-24145177.html) | Аппаратная подтяжка MOSFET к GND и резерв для I²C |
| USB 2.0 A–microUSB, 30 см, с передачей данных | 2 | 45 ₽ | 90 ₽ | [Амперкот](https://amperkot.ru/msk/catalog/kabel_usb_20_tip_a__microusb__dlina_30_sm-39171258.html) | Прошивка и диагностика обеих ESP32; кабель питания может не иметь линий данных |
| Выпрямительный диод 1N4001, 1 А, 50 В | 2 | 3 ₽ | 6 ₽ | [Амперкот](https://amperkot.ru/msk/catalog/vyipryamitelnyiy_diod_1n4001_in4001_do41_1a_50v-25202770.html) | Защита от выброса напряжения на маломощном 12-вольтовом вентиляторе; второй запасной |
| Термоусадочные соединители с клеем и припоем, 300 шт. | 1 | 455 ₽ | 455 ₽ | [Амперкот](https://amperkot.ru/msk/catalog/nabor_termousadochnyih_trubok_s_kleevyim_sloem_i_pripoem_dlya_provodov_1026_awg__6__025_mm2_300_shtuk-40415618.html) | Изоляция и разгрузка низковольтных соединений |

**Итого докупка: 3 928 ₽ без доставки.** Даже вместе с первоначальным практическим бюджетом 36–38 тыс. ₽ общая сумма остаётся ниже ограничения 50 тыс. ₽.

Диод ставится параллельно вентилятору: сторона с полосой к плюсу вентилятора, другая сторона к минусу со стороны MOSFET. Один резистор 4,7 кОм ставится между GPIO14 и GND. Сетевой кабель, автомат/предохранитель и закрытая коробка 230 В намеренно не добавлены в любительскую корзину: их тип и монтаж должен выбрать электрик по месту установки.
