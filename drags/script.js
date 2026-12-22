(function addMedFinderCompactStyles() {
    if (document.getElementById("medfinder-compact-styles")) return;
    const style = document.createElement("style");
    style.id = "medfinder-compact-styles";
    style.textContent = `
      #medicineResults .results-heading { margin:18px 0 12px; color:#263b32; font-size:1.15rem; }
      #medicineResults .mf-medicine-card { background:#fff; border:1px solid #e2e9df; border-radius:18px; padding:18px; margin:0 0 16px; box-shadow:0 5px 18px rgba(39,65,45,.07); overflow:hidden; }
      #medicineResults .mf-medicine-top { display:flex; align-items:flex-start; justify-content:space-between; gap:12px; flex-wrap:wrap; margin-bottom:12px; }
      #medicineResults .mf-medicine-name { font-size:1.18rem; line-height:1.35; margin:0; color:#263b32; }
      #medicineResults .mf-score-pill { background:#e8f2e5; color:#3d7048; padding:6px 10px; border-radius:999px; font-size:.78rem; font-weight:700; white-space:nowrap; }
      #medicineResults .mf-quick-info { display:flex; gap:7px; flex-wrap:wrap; margin:0 0 14px; }
      #medicineResults .mf-info-chip { display:inline-block; background:#f4f7f1; border:1px solid #e6ece2; color:#526252; padding:6px 9px; border-radius:9px; font-size:.82rem; }
      #medicineResults .mf-offers-section h5 { margin:12px 0 9px; color:#435d48; font-size:.92rem; }
      #medicineResults .pharmacy-offer { display:grid; grid-template-columns:minmax(0,1fr) auto; gap:5px 12px; align-items:center; background:#f8faf6; border:1px solid #e7ede3; border-radius:12px; padding:12px 13px; margin:8px 0; }
      #medicineResults .pharmacy-offer strong { grid-column:1; font-size:.9rem; line-height:1.35; color:#2e4133; }
      #medicineResults .pharmacy-offer p { grid-column:1; margin:0; font-size:.82rem; color:#69756a; }
      #medicineResults .pharmacy-offer p:first-of-type { font-size:1.05rem; font-weight:800; color:#2e6944; }
      #medicineResults .pharmacy-offer a { grid-column:2; grid-row:1 / span 5; align-self:center; text-decoration:none; background:#456b4d; color:white; padding:8px 11px; border-radius:9px; font-size:.78rem; font-weight:700; text-align:center; }
      #medicineResults .pharmacy-offer a:hover { background:#34553b; }
      #medicineResults .pharmacy-distance { color:#4e7554 !important; font-weight:700; }
      #medicineResults .offers-location-button, #medicineResults .offers-more-button { border:1px solid #d8e4d5; background:#eef5eb; color:#426447; padding:9px 13px; border-radius:10px; cursor:pointer; font-weight:700; margin:5px 0 10px; }
      #medicineResults .mf-medicine-details { margin-top:12px; border-top:1px solid #edf0eb; padding-top:10px; }
      #medicineResults .mf-medicine-details summary { cursor:pointer; color:#657765; font-size:.82rem; font-weight:700; }
      #medicineResults .mf-details-grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(210px,1fr)); gap:8px; margin-top:10px; }
      #medicineResults .mf-detail-row { display:flex; flex-direction:column; gap:3px; background:#fafbf9; padding:9px 10px; border-radius:8px; font-size:.78rem; }
      #medicineResults .mf-detail-row span { color:#7b867b; }
      #medicineResults .mf-detail-row strong { color:#37483a; overflow-wrap:anywhere; }
      @media(max-width:600px) { #medicineResults .mf-medicine-card { padding:13px; border-radius:14px; } #medicineResults .pharmacy-offer { grid-template-columns:1fr; } #medicineResults .pharmacy-offer a { grid-column:1; grid-row:auto; justify-self:start; margin-top:5px; } }
    `;
    document.head.appendChild(style);
})();




const API_URL = "http://127.0.0.1:8000";


const tabs = document.querySelectorAll(".tab");

const uploadArea = document.getElementById("uploadArea");
const uploadTitle = document.getElementById("uploadTitle");
const uploadDescription = document.getElementById("uploadDescription");

const fileInput = document.getElementById("fileInput");
const previewContainer = document.getElementById("previewContainer");

const nameSearch = document.getElementById("nameSearch");
const medicineName = document.getElementById("medicineName");

const searchBtn = document.getElementById("searchBtn");
const message = document.getElementById("message");
const medicineResults = document.getElementById("medicineResults");

let currentMode = "medicine";
let selectedFile = null;

let userLocationForOffers = null;
let lastSearchMedicines = [];
const OFFERS_INITIAL_LIMIT = 5;


function showMessage(text, isError = false) {
    message.textContent = text;
    message.classList.toggle("error", isError);
}

function clearResults() {
    medicineResults.replaceChildren();
}

function createTextElement(tag, text, className = "") {
    const element = document.createElement(tag);
    element.textContent = text;

    if (className) {
        element.className = className;
    }

    return element;
}

function showLoading(text) {
    clearResults();
    showMessage(text);
    searchBtn.disabled = true;
    searchBtn.textContent = "Обработка...";
}

function hideLoading() {
    searchBtn.disabled = false;
    searchBtn.textContent = "Найти препарат →";
}



function getSearchFilters() {
    const params = new URLSearchParams();
    const cityElement = document.getElementById("city");
    const priceElement = document.getElementById("price");
    const city = cityElement ? cityElement.value.trim() : "";
    const maxPrice = priceElement ? priceElement.value.trim() : "";
    if (city) params.set("city", city);
    if (maxPrice) params.set("max_price", maxPrice);
    return params.toString();
}

function calculateOfferDistance(lat1, lon1, lat2, lon2) {
    const toRad = value => value * Math.PI / 180;
    const R = 6371;
    const dLat = toRad(lat2 - lat1);
    const dLon = toRad(lon2 - lon1);
    const a = Math.sin(dLat / 2) ** 2 +
        Math.cos(toRad(lat1)) * Math.cos(toRad(lat2)) *
        Math.sin(dLon / 2) ** 2;
    return R * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
}

function getOfferCoordinates(offer) {
    const lat = Number(offer.latitude ?? offer.lat);
    const lon = Number(offer.longitude ?? offer.lon ?? offer.lng);
    return Number.isFinite(lat) && Number.isFinite(lon) &&
        Math.abs(lat) <= 90 && Math.abs(lon) <= 180
        ? { lat, lon }
        : null;
}

function displayPharmacyOffers(medicine, card) {
    const offers = [...(medicine.offers || [])];
    card.appendChild(createTextElement("h5", "Аптеки с предложением"));

    if (!offers.length) {
        card.appendChild(createTextElement("p", "Цены и предложения для этого препарата в базе не найдены.", "no-offers"));
        return;
    }

    if (userLocationForOffers) {
        offers.forEach(offer => {
            const coords = getOfferCoordinates(offer);
            offer._distanceKm = coords
                ? calculateOfferDistance(userLocationForOffers.lat, userLocationForOffers.lon, coords.lat, coords.lon)
                : null;
        });
        offers.sort((a, b) => {
            if (a._distanceKm == null && b._distanceKm == null) return 0;
            if (a._distanceKm == null) return 1;
            if (b._distanceKm == null) return -1;
            return a._distanceKm - b._distanceKm;
        });
    }

    if (!userLocationForOffers) {
        const locationButton = createTextElement("button", "Показать ближайшие аптеки", "offers-location-button");
        locationButton.type = "button";
        locationButton.addEventListener("click", (event) => {
            event.preventDefault();
            if (!navigator.geolocation) {
                showMessage("Браузер не поддерживает геолокацию.", true);
                return;
            }
            locationButton.disabled = true;
            locationButton.textContent = "Определяем местоположение…";
            navigator.geolocation.getCurrentPosition(
                position => {
                    userLocationForOffers = {
                        lat: position.coords.latitude,
                        lon: position.coords.longitude
                    };

                    locationButton.disabled = false;
                    locationButton.textContent = "Показать ближайшие аптеки";

                    displayMedicines(lastSearchMedicines);
                    showMessage("Аптеки отсортированы по расстоянию от вас.");
                },
                error => {
                    locationButton.disabled = false;
                    locationButton.textContent = "Показать ближайшие аптеки";
                    const messages = {
                        1: "Вы запретили доступ к геолокации.",
                        2: "Не удалось определить местоположение.",
                        3: "Истекло время ожидания геолокации."
                    };
                    showMessage(messages[error.code] || "Не удалось определить местоположение.", true);
                },
                { enableHighAccuracy: true, timeout: 30000, maximumAge: 0 }

            );
        });
        card.appendChild(locationButton);
    }

    const list = document.createElement("div");
    const initialCount = userLocationForOffers ? OFFERS_INITIAL_LIMIT : offers.length;

    function renderOffer(offer) {
        const offerCard = document.createElement("div");
        offerCard.className = "pharmacy-offer";
        offerCard.appendChild(createTextElement("strong", offer.pharmacy_name || "Аптека"));
        offerCard.appendChild(createTextElement("p", offer.price_tenge != null
            ? Number(offer.price_tenge).toLocaleString("ru-RU") + " ₸"
            : "Цена не указана"));

        if (offer.city) offerCard.appendChild(createTextElement("p", "Город: " + offer.city));
        if (offer.address) offerCard.appendChild(createTextElement("p", "Адрес: " + offer.address));
        if (offer._distanceKm != null) {
            offerCard.appendChild(createTextElement("p", "Расстояние: " + offer._distanceKm.toFixed(1) + " км", "pharmacy-distance"));
        }

        const coords = getOfferCoordinates(offer);
        if (coords) {
            const mapLink = document.createElement("a");
            const pharmacySearch = [offer.name || offer.pharmacy_name || offer.pharmacy, offer.address, offer.city || "Алматы"].filter(Boolean).join(", ");
            // Search by pharmacy name/address first; raw coordinates may point to an unrelated spot.
            mapLink.href = pharmacySearch
                ? `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(pharmacySearch)}`
                : `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(coords.lat + "," + coords.lon)}`;
            mapLink.textContent = "Открыть на карте";
            mapLink.target = "_blank";
            mapLink.rel = "noopener noreferrer";
            offerCard.appendChild(mapLink);
        }

        let availability = "Наличие не подтверждено";
        if (offer.availability === "in_stock") availability = "В наличии по данным источника";
        else if (offer.availability === "out_of_stock") availability = "Нет в наличии по данным источника";
        else if (Number(offer.quantity) > 0) availability = `В наличии по данным источника: ${offer.quantity} шт.`;
        else if (offer.availability) availability = String(offer.availability);
        offerCard.appendChild(createTextElement("p", availability));

        if (offer.updated_at) offerCard.appendChild(createTextElement("small", "Обновлено: " + offer.updated_at));
        if (offer.source) {
            const source = document.createElement("a");
            source.href = offer.source;
            source.textContent = "Источник предложения";
            source.target = "_blank";
            source.rel = "noopener noreferrer";
            offerCard.appendChild(source);
        }
        list.appendChild(offerCard);
    }

    offers.slice(0, initialCount).forEach(renderOffer);
    card.appendChild(list);

    if (userLocationForOffers && offers.length > initialCount) {
        const moreButton = createTextElement("button", `Показать ещё ${offers.length - initialCount}`, "offers-more-button");
        moreButton.type = "button";
        moreButton.addEventListener("click", () => {
            offers.slice(initialCount).forEach(renderOffer);
            moreButton.remove();
        });
        card.appendChild(moreButton);
    }
}

function displayMedicines(medicines) {
    lastSearchMedicines = medicines || [];
    clearResults();

    if (!medicines || medicines.length === 0) {
        medicineResults.appendChild(createTextElement("p", "Совпадений не найдено. Попробуйте другое название или более чёткую фотографию.", "no-results"));
        return;
    }

    medicineResults.appendChild(createTextElement("h3", `Найдено совпадений: ${medicines.length}`, "results-heading"));

    medicines.forEach(medicine => {
        const card = document.createElement("article");
        card.className = "medicine-result-card mf-medicine-card";

        const top = document.createElement("div");
        top.className = "mf-medicine-top";
        top.appendChild(createTextElement("h4", medicine.trade_name || "Название не указано", "mf-medicine-name"));

        if (medicine.match_score !== undefined) {
            top.appendChild(createTextElement("span", `Совпадение ${Math.round(Number(medicine.match_score) * 100)}%`, "mf-score-pill"));
        }
        card.appendChild(top);

        const quickInfo = document.createElement("div");
        quickInfo.className = "mf-quick-info";
        [
            medicine.inn ? ["Вещество", medicine.inn] : null,
            medicine.dosage_form ? ["Форма", medicine.dosage_form] : null,
            medicine.dispensing_form ? ["Отпуск", medicine.dispensing_form] : null
        ].filter(Boolean).forEach(([label, value]) => {
            const chip = document.createElement("span");
            chip.className = "mf-info-chip";
            chip.append(createTextElement("b", label + ":"), document.createTextNode(" " + value));
            quickInfo.appendChild(chip);
        });
        if (quickInfo.childElementCount) card.appendChild(quickInfo);

        const offersWrap = document.createElement("section");
        offersWrap.className = "mf-offers-section";
        displayPharmacyOffers(medicine, offersWrap);
        card.appendChild(offersWrap);

        const fields = [
            ["Регистрационный номер", medicine.registration_number],
            ["Производитель", medicine.manufacturer],
            ["Страна", medicine.country],
            ["Код АТХ", medicine.atc_code]
        ].filter(([label, value]) => value && value !== "Нет данных");

        if (fields.length) {
            const details = document.createElement("details");
            details.className = "mf-medicine-details";
            details.appendChild(createTextElement("summary", "Подробная информация о препарате"));
            const grid = document.createElement("div");
            grid.className = "mf-details-grid";
            fields.forEach(([label, value]) => {
                const row = document.createElement("div");
                row.className = "mf-detail-row";
                row.append(createTextElement("span", label), createTextElement("strong", String(value)));
                grid.appendChild(row);
            });
            details.appendChild(grid);
            card.appendChild(details);
        }

        medicineResults.appendChild(card);
    });

    medicineResults.appendChild(createTextElement("p", "Результаты предварительные. Сверьте название, дозировку и лекарственную форму с упаковкой. Не используйте результат для самостоятельной замены назначенного препарата.", "medicine-disclaimer"));
}


function displayRecognizedText(data) {
    clearResults();

    const recognizedDetails = document.createElement("details");
    recognizedDetails.className = "recognized-details";

    const summary = document.createElement("summary");
    summary.textContent = "Показать распознанный текст рецепта";

    const textBlock = createTextElement(
        "pre",
        data.full_text || "Текст не распознан",
        "recognized-text"
    );

    recognizedDetails.append(summary, textBlock);
    medicineResults.appendChild(recognizedDetails);

    medicineResults.appendChild(
        createTextElement(
            "p",
            "Проверьте распознанный текст вручную. OCR может ошибаться, особенно в названиях и дозировках. Не используйте автоматически распознанный рецепт как назначение.",
            "medicine-disclaimer"
        )
    );
}


tabs.forEach(tab => {
    tab.addEventListener("click", () => {
        tabs.forEach(item => item.classList.remove("active"));
        tab.classList.add("active");

        currentMode = tab.dataset.mode;

        previewContainer.replaceChildren();
        fileInput.value = "";
        selectedFile = null;

        showMessage("");
        clearResults();

        if (currentMode === "medicine") {
            uploadArea.style.display = "block";
            nameSearch.style.display = "none";

            uploadTitle.textContent =
                "Загрузите фотографию лекарства";

            uploadDescription.textContent =
                "Название препарата должно быть хорошо видно.";

            fileInput.accept = "image/jpeg,image/png,image/webp";
        } else if (currentMode === "prescription") {
            uploadArea.style.display = "block";
            nameSearch.style.display = "none";

            uploadTitle.textContent =
                "Загрузите фотографию рецепта";

            uploadDescription.textContent =
                "Убедитесь, что текст хорошо освещён и читаем.";

            fileInput.accept = "image/jpeg,image/png,image/webp";
        } else {
            uploadArea.style.display = "none";
            nameSearch.style.display = "block";
        }
    });
});


fileInput.addEventListener("change", () => {
    const file = fileInput.files[0];

    if (!file) return;

    const allowedTypes = [
        "image/jpeg",
        "image/png",
        "image/webp"
    ];

    if (!allowedTypes.includes(file.type)) {
        showMessage("Поддерживаются JPG, PNG и WEBP.", true);
        fileInput.value = "";
        selectedFile = null;
        return;
    }

    if (file.size > 10 * 1024 * 1024) {
        showMessage("Максимальный размер фотографии — 10 МБ.", true);
        fileInput.value = "";
        selectedFile = null;
        return;
    }

    selectedFile = file;

    const imageURL = URL.createObjectURL(file);
    const image = document.createElement("img");

    image.src = imageURL;
    image.alt = "Предпросмотр фотографии";

    previewContainer.replaceChildren(image);

    const fileInfo = createTextElement(
        "p",
        "Выбран файл: " + file.name
    );

    previewContainer.appendChild(fileInfo);

    showMessage("Фотография загружена. Можно начинать распознавание.");
});



async function searchByName() {
    const query = medicineName.value.trim();

    if (!query) {
        showMessage("Введите название препарата.", true);
        return;
    }

    showLoading("Ищем препарат в базе MedFinder...");

    try {
        const filters = getSearchFilters();
        const url = `${API_URL}/api/medicines?q=${encodeURIComponent(query)}${filters ? "&" + filters : ""}`;

        const response = await fetch(url);

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.detail || "Ошибка поиска");
        }

        displayMedicines(data.medicines);

        showMessage(
            data.count > 0
                ? `Поиск завершён. Найдено записей: ${data.count}.`
                : "По вашему запросу совпадений не найдено."
        );

    } catch (error) {
        console.error(error);

        showMessage(
            "Не удалось связаться с сервером. Проверьте, запущен ли Python API.",
            true
        );
    } finally {
        hideLoading();
    }
}


async function scanMedicinePhoto() {
    if (!selectedFile) {
        showMessage("Сначала загрузите фотографию лекарства.", true);
        return;
    }

    const formData = new FormData();
    formData.append("file", selectedFile);

    showLoading("Распознаём упаковку и ищем препарат...");

    try {
        const filters = getSearchFilters();
        const scanUrl = `${API_URL}/api/scan${filters ? "?" + filters : ""}`;
        const response = await fetch(scanUrl, {
            method: "POST",
            body: formData
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.detail || "Ошибка распознавания");
        }


        const quality = data.quality_check;
        if (quality) {
            const qualityBox = document.createElement("div");
            qualityBox.className = "recognized-preview";
            const qualityTitle = document.createElement("h4");
            qualityTitle.textContent = "Проверка качества фото (KNN)";
            const qualityText = document.createElement("p");
            if (quality.good_quality === true) {
                qualityText.textContent = "🟢 Фото классифицировано как хорошее. " + (quality.message || "");
            } else if (quality.good_quality === false) {
                qualityText.textContent = "🟠 Фото классифицировано как плохое; OCR может ошибаться. " + (quality.message || "");
            } else {
                qualityText.textContent = "⚪ KNN-проверка недоступна: " + (quality.message || quality.status || "неизвестная ошибка");
            }
            qualityBox.appendChild(qualityTitle);
            qualityBox.appendChild(qualityText);
            medicineResults.prepend(qualityBox);
        }

        displayMedicines(data.matches);

        const recognized = data.recognized_text || "";

        const recognizedBlock = document.createElement("div");
        recognizedBlock.className = "recognized-preview";

        const recognizedDetails = document.createElement("details");
        recognizedDetails.className = "recognized-details";

        const recognizedSummary = document.createElement("summary");
        recognizedSummary.textContent = "Показать распознанный текст";

        recognizedDetails.appendChild(recognizedSummary);
        recognizedDetails.appendChild(
            createTextElement(
                "pre",
                recognized || "Текст не распознан",
                "recognized-text"
            )
        );

        recognizedBlock.appendChild(recognizedDetails);

        medicineResults.prepend(recognizedBlock);

        showMessage(
            `Распознавание завершено. Найдено совпадений: ${data.matches_count}.`
        );

    } catch (error) {
        console.error(error);

        showMessage(
            error.message || "Не удалось распознать фотографию.",
            true
        );
    } finally {
        hideLoading();
    }
}


async function recognizePrescription() {
    if (!selectedFile) {
        showMessage("Сначала загрузите фотографию рецепта.", true);
        return;
    }

    const formData = new FormData();
    formData.append("file", selectedFile);

    showLoading("Распознаём текст рецепта...");

    try {
        const response = await fetch(
            `${API_URL}/api/ocr`,
            {
                method: "POST",
                body: formData
            }
        );

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.detail || "Ошибка распознавания");
        }

        displayRecognizedText(data);

        showMessage("Текст извлечён. Проверьте его точность.");

    } catch (error) {
        console.error(error);

        showMessage(
            error.message || "Не удалось распознать рецепт.",
            true
        );
    } finally {
        hideLoading();
    }
}



searchBtn.addEventListener("click", async () => {
    showMessage("");
    clearResults();

    if (currentMode === "name") {
        await searchByName();
        return;
    }

    if (currentMode === "medicine") {
        await scanMedicinePhoto();
        return;
    }

    if (currentMode === "prescription") {
        await recognizePrescription();
    }
});


medicineName.addEventListener("keydown", event => {
    if (event.key === "Enter") {
        searchByName();
    }
});


const mapElement = document.getElementById("pharmacyMap");

if (mapElement && typeof L !== "undefined") {

    const pharmacyMap = L.map("pharmacyMap").setView(
        [43.2389, 76.8897],
        13
    );

    L.tileLayer(
        "https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png",
        {
            attribution: "&copy; OpenStreetMap contributors",
            maxZoom: 19
        }
    ).addTo(pharmacyMap);

    let userCoordinates = null;
    let userMarker = null;

    let pharmacyMarkers = [];
    let pharmacyData = [];

    const statusElement =
        document.getElementById("pharmacyStatus");

    const pharmacyList =
        document.getElementById("pharmacyList");

    const pharmacyCount =
        document.getElementById("pharmacyCount");

    const locateButton =
        document.getElementById("locateMeBtn");

    const findButton =
        document.getElementById("findPharmaciesBtn");

    const radiusSelect =
        document.getElementById("pharmacyRadius");

    const headerLocationButton =
        document.getElementById("locationBtn");


    function calculateDistance(lat1, lon1, lat2, lon2) {
        const R = 6371;

        const dLat = (lat2 - lat1) * Math.PI / 180;
        const dLon = (lon2 - lon1) * Math.PI / 180;

        const a =
            Math.sin(dLat / 2) ** 2 +
            Math.cos(lat1 * Math.PI / 180) *
            Math.cos(lat2 * Math.PI / 180) *
            Math.sin(dLon / 2) ** 2;

        const c = 2 * Math.atan2(
            Math.sqrt(a),
            Math.sqrt(1 - a)
        );

        return R * c;
    }


    function getUserLocation() {
        if (!navigator.geolocation) {
            statusElement.textContent =
                "Браузер не поддерживает геолокацию.";
            return;
        }

        statusElement.textContent =
            "Определяем ваше местоположение...";

        locateButton.disabled = true;

        navigator.geolocation.getCurrentPosition(
            async position => {
                userCoordinates = {
                    lat: position.coords.latitude,
                    lon: position.coords.longitude
                };

console.log("Мои координаты:", userCoordinates);
console.log("Погрешность:", position.coords.accuracy, "метров");

                pharmacyMap.setView(
                    [userCoordinates.lat, userCoordinates.lon],
                    15
                );

                if (userMarker) {
                    pharmacyMap.removeLayer(userMarker);
                }

                userMarker = L.circleMarker(
                    [userCoordinates.lat, userCoordinates.lon],
                    {
                        radius: 10,
                        color: "#FFFFFF",
                        weight: 3,
                        fillColor: "#3478F6",
                        fillOpacity: 1
                    }
                ).addTo(pharmacyMap);

                userMarker.bindPopup("Ваше местоположение");

                locateButton.disabled = false;

               statusElement.textContent = "Местоположение определено.";
            },

            error => {
                const errors = {
                    1: "Вы запретили доступ к геолокации.",
                    2: "Не удалось определить местоположение.",
                    3: "Истекло время ожидания геолокации."
                };

                statusElement.textContent =
                    errors[error.code] ||
                    "Ошибка определения местоположения.";

                locateButton.disabled = false;
            },

            {
                enableHighAccuracy: true,
                timeout: 15000,
                maximumAge: 60000
            }
        );
    }


    function clearMarkers() {
        pharmacyMarkers.forEach(marker => {
            pharmacyMap.removeLayer(marker);
        });

        pharmacyMarkers = [];
    }


    function createPharmacyCard(pharmacy) {
        const card = document.createElement("div");
        card.className = "pharmacy-item";

        const title = createTextElement(
            "h4",
            pharmacy.name || "Аптека без названия"
        );

        const address = createTextElement(
            "p",
            pharmacy.address || "Адрес не указан"
        );

        const distance = createTextElement(
            "span",
            pharmacy.distance.toFixed(2) + " км от вас",
            "pharmacy-distance"
        );

        card.append(title, address, distance);

        card.addEventListener("click", () => {
            pharmacyMap.setView(
                [pharmacy.lat, pharmacy.lon],
                17
            );

            pharmacy.marker.openPopup();
        });

        return card;
    }


    let nearbyRequestId = 0;

    async function loadNearbyPharmacies() {
        console.log("Запрос ближайших аптек с координатами:", userCoordinates);
        // return;
    
        if (!userCoordinates) {
            statusElement.textContent = "Сначала определите местоположение.";
            return;
        }

        // Не очищаем текущие маркеры и список заранее:
        // если backend упадёт, предыдущие данные останутся на карте.
        const requestId = ++nearbyRequestId;
        statusElement.textContent = "Ищем аптеки поблизости...";

        const radius = Number(radiusSelect.value);
        const lat = userCoordinates.lat;
        const lon = userCoordinates.lon;
// console.log(`Запрос аптек в радиусе ${radius} км от (${lat}, ${lon})`);return;
        try {
            const response = await fetch(
                `${API_URL}/api/nearby-pharmacies?lat=${encodeURIComponent(lat)}&lon=${encodeURIComponent(lon)}&radius=${encodeURIComponent(radius * 1000)}`
            );
// console.log("Ответ от backend:", response); throw new Error("Тестовая ошибка"); // тестируем обработку ошибки
            if (!response.ok) {
                let detail = "Ошибка получения данных аптек";
                try {
                    detail = (await response.json()).detail || detail;
                } catch (_) {}
                throw new Error(detail);
            }

            const data = await response.json();
            const rawPharmacies = Array.isArray(data.pharmacies) ? data.pharmacies : [];

            const nextPharmacies = rawPharmacies.map(item => {
                const pharmacyLat = Number(item.lat ?? item.center?.lat);
                const pharmacyLon = Number(item.lon ?? item.center?.lon);
                return {
                    name: item.name || item.tags?.name || item.tags?.brand || "Аптека",
                    address: item.address || [
                        item.tags?.["addr:street"],
                        item.tags?.["addr:housenumber"],
                        item.tags?.["addr:suburb"],
                        item.tags?.["addr:city"]
                    ].filter(Boolean).join(", "),
                    lat: pharmacyLat,
                    lon: pharmacyLon,
                    phone: item.phone || "",
                    opening_hours: item.opening_hours || ""
                };
            }).filter(item =>
                Number.isFinite(item.lat) &&
                Number.isFinite(item.lon) &&
                item.lat >= -90 && item.lat <= 90 &&
                item.lon >= -180 && item.lon <= 180
            );

            nextPharmacies.forEach(pharmacy => {
                pharmacy.distance = calculateDistance(lat, lon, pharmacy.lat, pharmacy.lon);
            });
            nextPharmacies.sort((a, b) => a.distance - b.distance);

            // Не позволяем более старому запросу затереть результат нового.
            if (requestId !== nearbyRequestId) return;

            // Пустой ответ не стирает уже отображённые данные: он может быть
            // следствием временного сбоя/неполного ответа источника.
            if (nextPharmacies.length === 0 && pharmacyData.length > 0) {
                statusElement.textContent =
                    "Источник вернул 0 аптек. Сохранили ранее найденные; попробуйте позже.";
                return;
            }

            clearMarkers();
            pharmacyList.replaceChildren();
            pharmacyData = nextPharmacies;

            pharmacyData.forEach(pharmacy => {
                const marker = L.circleMarker(
                    [pharmacy.lat, pharmacy.lon],
                    {
                        radius: 8,
                        color: "#FFFFFF",
                        weight: 2,
                        fillColor: "#72966C",
                        fillOpacity: 1
                    }
                ).addTo(pharmacyMap);

                const popup = document.createElement("div");
                popup.append(
                    createTextElement("strong", pharmacy.name || "Аптека"),
                    createTextElement("p", pharmacy.address || "Адрес не указан"),
                    createTextElement("p", pharmacy.distance.toFixed(2) + " км от вас")
                );
                marker.bindPopup(popup);
                pharmacy.marker = marker;
                pharmacyMarkers.push(marker);
            });

            pharmacyData.forEach(pharmacy => {
                pharmacyList.appendChild(createPharmacyCard(pharmacy));
            });

            pharmacyCount.textContent = pharmacyData.length;

            if (pharmacyData.length === 0) {
                pharmacyList.appendChild(createTextElement(
                    "p",
                    "В выбранном радиусе аптек не найдено. Проверьте подключение backend и источник данных."
                ));
            }

            statusElement.textContent = "Найдено аптек: " + pharmacyData.length;

        } catch (error) {
            console.error("Nearby pharmacies load error:", error);
            if (requestId === nearbyRequestId) {
                statusElement.textContent =
                    "Не удалось загрузить аптеки. Ваш маркер местоположения сохранён. " +
                    (error.message || "Попробуйте позже.");
            }
        }
    }

    locateButton.addEventListener(
        "click",
        getUserLocation
    );

    findButton.addEventListener("click", () => {
        if (userCoordinates) {
            loadNearbyPharmacies();
        } else {
            getUserLocation();
        }
    });

    radiusSelect.addEventListener("change", () => {
        if (userCoordinates) {
            loadNearbyPharmacies();
        }
    });

    headerLocationButton.addEventListener("click", () => {
        document.getElementById("pharmacies").scrollIntoView({
            behavior: "smooth"
        });

        if (!userCoordinates) {
            getUserLocation();
        } else {
            pharmacyMap.setView(
                [userCoordinates.lat, userCoordinates.lon],
                15
            );
        }
    });

    window.addEventListener("load", () => {
        setTimeout(() => {
            pharmacyMap.invalidateSize();
        }, 300);
    });
}