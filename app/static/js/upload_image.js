document.querySelectorAll('.imageInput').forEach(input => {

    input.addEventListener('change', function () {

        const file = this.files[0];
        if (!file) return;

        const wrapper = this.closest('.uploadImageBlock');
        if (!wrapper) {
            console.warn('uploadImageBlock not found');
            return;
        }

        const preview = wrapper.querySelector('.imagePreview');
        const img = wrapper.querySelector('.previewImg');
        const errorBlock = wrapper.querySelector('.uploadImageValidationError');

        if (errorBlock) errorBlock.textContent = '';

        const allowedExtensions = ['.png', '.jpg', '.jpeg', '.webp', '.svg'];
        const fileExtension = file.name.substring(file.name.lastIndexOf('.')).toLowerCase();

        if (!allowedExtensions.includes(fileExtension)) {
            if (errorBlock) errorBlock.textContent = 'Неподдерживаемый формат!';
            this.value = '';
            return;
        }

        const maxSize = 3 * 1024 * 1024;

        if (file.size > maxSize) {
            if (errorBlock) errorBlock.textContent = 'Файл слишком большой! Максимум 3MB';
            this.value = '';
            return;
        }

        const reader = new FileReader();

        reader.onload = function (e) {
            if (img) {
                img.src = e.target.result;
            }

            // НЕ трогаем display для bootstrap ratio
            if (preview) {
                preview.classList.add('has-image');
            }
        };

        reader.readAsDataURL(file);
    });

});