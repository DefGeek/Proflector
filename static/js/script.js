document.addEventListener('DOMContentLoaded', function() {
    const originalFileInput = document.getElementById('originalFile');
    const selectedFileName = document.getElementById('selectedFileName');
    let selectedOption = null;

    if (originalFileInput) {
        originalFileInput.addEventListener('change', function() {
            if (this.files.length > 0) {
                document.getElementById('originalText').value = '';
                selectedFileName.innerHTML = `<i class="bi bi-file-text me-1"></i> ${this.files[0].name}`;
                selectedFileName.className = 'text-success small mt-2';

                updateCardSelection('file');
                selectedOption = 'file';
            }
        });

        originalFileInput.addEventListener('click', function(e) {
            e.stopPropagation();
        });
    }

    const originalTextArea = document.getElementById('originalText');
    if (originalTextArea) {
        originalTextArea.addEventListener('focus', function() {
            if (originalFileInput && originalFileInput.files.length > 0) {
                originalFileInput.value = '';
                selectedFileName.innerHTML = 'Файл не выбран';
                selectedFileName.className = 'text-muted small mt-2';
            }

            updateCardSelection('text');
            selectedOption = 'text';
        });

        originalTextArea.addEventListener('click', function(e) {
            e.stopPropagation();
        });

        if (originalTextArea.value.trim()) {
            updateCardSelection('text');
            selectedOption = 'text';
        }
    }

    function updateCardSelection(selected) {
        document.querySelectorAll('.card').forEach(card => {
            card.classList.remove('border-primary', 'bg-light');
        });

        if (selected === 'file') {
            const fileCard = originalFileInput ? originalFileInput.closest('.card') : null;
            if (fileCard) {
                fileCard.classList.add('border-primary', 'bg-light');
            }
        } else if (selected === 'text') {
            const textCard = originalTextArea ? originalTextArea.closest('.card') : null;
            if (textCard) {
                textCard.classList.add('border-primary', 'bg-light');
            }
        }
    }

    window.selectOption = function(option) {
        if (option === 'file') {
            if (originalFileInput) {
                originalFileInput.click();
            }
        } else if (option === 'text') {
            if (originalTextArea) {
                originalTextArea.focus();
            }
        }
    };

    const fileUploadArea = document.querySelector('.file-upload-area');
    const fileInput = document.getElementById('fileInput');
    const fileList = document.getElementById('fileList');

    if (fileUploadArea && fileInput) {
        fileUploadArea.addEventListener('click', (e) => {
            if (!e.target.closest('.btn-outline-danger')) {
                fileInput.click();
            }
        });

        fileUploadArea.addEventListener('dragover', (e) => {
            e.preventDefault();
            fileUploadArea.classList.add('dragover');
        });

        fileUploadArea.addEventListener('dragleave', () => {
            fileUploadArea.classList.remove('dragover');
        });

        fileUploadArea.addEventListener('drop', (e) => {
            e.preventDefault();
            fileUploadArea.classList.remove('dragover');

            if (e.dataTransfer.files.length) {
                fileInput.files = e.dataTransfer.files;
                updateTranscribedFileList();
            }
        });

        fileInput.addEventListener('change', updateTranscribedFileList);

        function updateTranscribedFileList() {
            fileList.innerHTML = '';

            if (fileInput.files.length === 0) {
                fileList.innerHTML = '<div class="text-muted text-center small">Файлы не выбраны</div>';
                return;
            }

            Array.from(fileInput.files).forEach((file, index) => {
                const fileItem = document.createElement('div');
                fileItem.className = 'file-item';
                fileItem.innerHTML = `
                    <div>
                        <i class="bi bi-file-text me-2"></i>
                        <span class="fw-medium">${file.name}</span>
                        <small class="text-muted ms-2">(${(file.size / 1024).toFixed(1)} KB)</small>
                    </div>
                    <button type="button" class="btn btn-sm btn-outline-danger"
                            onclick="removeTranscribedFile(${index})">
                        <i class="bi bi-x"></i>
                    </button>
                `;
                fileList.appendChild(fileItem);
            });
        }
    }

    window.removeTranscribedFile = function(index) {
        if (fileInput) {
            const dt = new DataTransfer();
            const files = Array.from(fileInput.files);

            files.forEach((file, i) => {
                if (i !== index) {
                    dt.items.add(file);
                }
            });

            fileInput.files = dt.files;

            const fileList = document.getElementById('fileList');
            fileList.innerHTML = '';

            if (fileInput.files.length === 0) {
                fileList.innerHTML = '<div class="text-muted text-center small">Файлы не выбраны</div>';
                return;
            }

            Array.from(fileInput.files).forEach((file, idx) => {
                const fileItem = document.createElement('div');
                fileItem.className = 'file-item';
                fileItem.innerHTML = `
                    <div>
                        <i class="bi bi-file-text me-2"></i>
                        <span class="fw-medium">${file.name}</span>
                        <small class="text-muted ms-2">(${(file.size / 1024).toFixed(1)} KB)</small>
                    </div>
                    <button type="button" class="btn btn-sm btn-outline-danger"
                            onclick="removeTranscribedFile(${idx})">
                        <i class="bi bi-x"></i>
                    </button>
                `;
                fileList.appendChild(fileItem);
            });
        }
    };

    window.addTextField = function() {
        const textFields = document.getElementById('textFields');
        const count = textFields.children.length + 1;

        const newField = document.createElement('div');
        newField.className = 'mb-3';
        newField.innerHTML = `
            <label class="form-label">Текст ${count}:</label>
            <textarea name="transcribed_text_${count}" class="form-control" rows="3"
                      placeholder="Вставьте транскрибированный текст..."></textarea>
        `;
        textFields.appendChild(newField);
    };

    const form = document.getElementById('comparisonForm');
    if (form) {
        form.addEventListener('submit', function(e) {
            const originalFile = form.querySelector('[name="original_file"]');
            const originalText = form.querySelector('[name="original_text"]').value.trim();
            const hasFile = originalFile && originalFile.files.length > 0;
            const hasText = originalText.length > 0;

            if (!hasFile && !hasText) {
                e.preventDefault();
                showAlert('Добавьте оригинальный текст (файл или ввод)', 'danger');
                return;
            }

            if (hasFile && hasText) {
                e.preventDefault();
                showAlert('Выберите только один вариант для оригинала: либо файл, либо текст', 'danger');
                return;
            }

            const transcribedFiles = fileInput ? fileInput.files.length : 0;
            let hasTranscribedTexts = false;
            document.querySelectorAll('textarea[name^="transcribed_text_"]').forEach(textarea => {
                if (textarea.value.trim()) hasTranscribedTexts = true;
            });

            if (transcribedFiles === 0 && !hasTranscribedTexts) {
                e.preventDefault();
                showAlert('Добавьте хотя бы один транскрибированный текст', 'danger');
                return;
            }
        });
    }

    function showAlert(message, type) {
        const existingAlert = document.querySelector('.alert.alert-dismissible');
        if (existingAlert) {
            existingAlert.remove();
        }

        const alertDiv = document.createElement('div');
        alertDiv.className = `alert alert-${type} alert-dismissible fade show`;
        alertDiv.innerHTML = `
            <i class="bi bi-exclamation-triangle me-2"></i>
            ${message}
            <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
        `;

        const container = document.querySelector('.container');
        if (container) {
            container.insertBefore(alertDiv, container.firstChild);
        }
    }


    if (originalFileInput && originalFileInput.files.length > 0) {
        updateCardSelection('file');
        selectedOption = 'file';
        selectedFileName.innerHTML = `<i class="bi bi-file-text me-1"></i> ${originalFileInput.files[0].name}`;
        selectedFileName.className = 'text-success small mt-2';
    } else if (originalTextArea && originalTextArea.value.trim()) {
        updateCardSelection('text');
        selectedOption = 'text';
    }
});

// Обработчик отправки формы
const comparisonForm = document.getElementById('comparisonForm');
if (comparisonForm) {
    comparisonForm.addEventListener('submit', function(e) {
        // Проверяем валидность формы
        const originalFile = document.getElementById('originalFile');
        const originalText = document.getElementById('originalText');
        const hasFile = originalFile && originalFile.files.length > 0;
        const hasText = originalText && originalText.value.trim().length > 0;

        // Проверка оригинала
        if (!hasFile && !hasText) {
            e.preventDefault();
            showAlert('Добавьте оригинальный текст (файл или ввод)', 'danger');
            return;
        }

        if (hasFile && hasText) {
            e.preventDefault();
            showAlert('Выберите только один вариант для оригинала: либо файл, либо текст', 'danger');
            return;
        }

        // Проверка транскрибированных текстов
        const fileInput = document.getElementById('fileInput');
        const transcribedFiles = fileInput ? fileInput.files.length : 0;
        let hasTranscribedTexts = false;

        document.querySelectorAll('textarea[name^="transcribed_text_"]').forEach(textarea => {
            if (textarea.value.trim().length > 0) {
                hasTranscribedTexts = true;
            }
        });

        if (transcribedFiles === 0 && !hasTranscribedTexts) {
            e.preventDefault();
            showAlert('Добавьте хотя бы один транскрибированный текст', 'danger');
            return;
        }

        // Если все проверки пройдены, показываем индикатор загрузки
        const submitButton = document.getElementById('submitButton');
        const loadingSpinner = document.getElementById('loadingSpinner');

        if (submitButton) {
            submitButton.disabled = true;
            submitButton.innerHTML = '<i class="bi bi-hourglass-split me-2"></i>Обработка...';
        }

        if (loadingSpinner) {
            loadingSpinner.classList.remove('d-none');
            loadingSpinner.classList.add('fade-in');
        }

        // Также можно показать модальное окно
        const loadingModal = new bootstrap.Modal(document.getElementById('loadingModal'));
        loadingModal.show();

        // Форма продолжит отправку автоматически
    });
}

// Функция показа алерта
function showAlert(message, type) {
    const existingAlert = document.querySelector('.alert.alert-dismissible');
    if (existingAlert) {
        existingAlert.remove();
    }

    const alertDiv = document.createElement('div');
    alertDiv.className = `alert alert-${type} alert-dismissible fade show`;
    alertDiv.innerHTML = `
        <i class="bi bi-exclamation-triangle me-2"></i>
        ${message}
        <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
    `;

    const container = document.querySelector('.container');
    if (container) {
        container.insertBefore(alertDiv, container.firstChild);
    }
}

// Также добавьте глобальную функцию для сброса состояния при ошибке
window.resetFormState = function() {
    const submitButton = document.getElementById('submitButton');
    const loadingSpinner = document.getElementById('loadingSpinner');

    if (submitButton) {
        submitButton.disabled = false;
        submitButton.innerHTML = '<i class="bi bi-play-circle me-2"></i>Запустить сравнение';
    }

    if (loadingSpinner) {
        loadingSpinner.classList.add('d-none');
    }

    const loadingModalEl = document.getElementById('loadingModal');
    if (loadingModalEl) {
        const modal = bootstrap.Modal.getInstance(loadingModalEl);
        if (modal) {
            modal.hide();
        }
    }
};

// Обработчик ошибок загрузки страницы
window.addEventListener('pageshow', function(event) {
    // Сбрасываем состояние формы при возврате на страницу
    resetFormState();
});

// Обработчик перед уходом со страницы (для навигации назад)
window.addEventListener('beforeunload', function() {
    resetFormState();
});