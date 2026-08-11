document.addEventListener('DOMContentLoaded', () => {
    // DOM Elements
    const form = document.getElementById('prisonerForm');
    const submitBtn = document.getElementById('submitBtn');
    const btnSpinner = document.getElementById('btnSpinner');
    const btnText = document.getElementById('btnText');

    const successBanner = document.getElementById('successBanner');
    const errorBanner = document.getElementById('errorBanner');
    const errorMessage = document.getElementById('errorMessage');

    const resPrisonNumber = document.getElementById('resPrisonNumber');
    const btnDownloadPDF = document.getElementById('btnDownloadPDF');
    const btnPreviewPDF = document.getElementById('btnPreviewPDF');
    const btnDownloadJSON = document.getElementById('btnDownloadJSON');

    // Auto-calculate Age when Date of Birth changes
    const dobInput = document.getElementById('date_of_birth');
    const ageInput = document.getElementById('age');

    if (dobInput && ageInput) {
        dobInput.addEventListener('change', () => {
            if (dobInput.value) {
                const dob = new Date(dobInput.value);
                const today = new Date();
                let age = today.getFullYear() - dob.getFullYear();
                const monthDiff = today.getMonth() - dob.getMonth();
                
                if (monthDiff < 0 || (monthDiff === 0 && today.getDate() < dob.getDate())) {
                    age--;
                }
                ageInput.value = age > 0 ? age : 0;
            }
        });
    }

    // Set default Admission / Declaration date to today
    const dateOfAdmission = document.getElementById('date_of_admission');
    const declarationDate = document.getElementById('declaration_date');
    const todayStr = new Date().toISOString().split('T')[0];

    if (dateOfAdmission && !dateOfAdmission.value) {
        dateOfAdmission.value = todayStr;
    }
    if (declarationDate && !declarationDate.value) {
        declarationDate.value = todayStr;
    }

    // Form Submit Handler
    if (form) {
        form.addEventListener('submit', async (e) => {
            e.preventDefault();

            // Hide previous alert banners
            hideBanners();

            // Validate Photo File Size before sending (client-side check)
            const photoInput = document.getElementById('photo');
            if (photoInput && photoInput.files.length > 0) {
                const fileSizeMB = photoInput.files[0].size / (1024 * 1024);
                if (fileSizeMB > 5) {
                    showError('Photograph file size must be less than 5MB.');
                    return;
                }
            }

            // Set Loading UI State
            setLoading(true);

            // Prepare Form Data (includes file uploads and multi-select values)
            const formData = new FormData(form);

            try {
                const response = await fetch('/generate', {
                    method: 'POST',
                    body: formData
                });

                const result = await response.json();

                if (response.ok && result.status === 'success') {
                    // Populate Prison Number
                    if (resPrisonNumber) {
                        resPrisonNumber.textContent = result.prison_number;
                    }

                    // Direct Supabase Public Storage URLs
                    if (btnDownloadPDF) {
                        btnDownloadPDF.href = result.pdf_url;
                        btnDownloadPDF.setAttribute('download', `PRISON_${result.prison_number}.pdf`);
                        btnDownloadPDF.setAttribute('target', '_blank');
                    }

                    if (btnPreviewPDF) {
                        btnPreviewPDF.href = result.pdf_url;
                        btnPreviewPDF.setAttribute('target', '_blank');
                    }

                    if (btnDownloadJSON) {
                        btnDownloadJSON.href = `/download/json/${result.prison_number}`;
                    }

                    // Display Success Banner & Scroll into View
                    if (successBanner) {
                        successBanner.classList.remove('hidden');
                        successBanner.scrollIntoView({ behavior: 'smooth' });
                    }

                    // Optional: Reset form fields after successful upload
                    form.reset();

                } else {
                    // Display Server Error Message
                    showError(result.message || 'An unexpected error occurred while processing the dossier.');
                }

            } catch (err) {
                console.error('Fetch Error:', err);
                showError('Network error or server failed to respond. Please check your connection.');
            } finally {
                setLoading(false);
            }
        });
    }

    // Helper Functions
    function setLoading(isLoading) {
        if (!submitBtn) return;
        
        submitBtn.disabled = isLoading;
        if (isLoading) {
            if (btnSpinner) btnSpinner.classList.remove('hidden');
            if (btnText) btnText.textContent = 'Uploading & Generating Dossier...';
        } else {
            if (btnSpinner) btnSpinner.classList.add('hidden');
            if (btnText) btnText.textContent = 'Submit & Generate PDF Dossier';
        }
    }

    function showError(msg) {
        if (errorMessage) errorMessage.textContent = msg;
        if (errorBanner) {
            errorBanner.classList.remove('hidden');
            errorBanner.scrollIntoView({ behavior: 'smooth' });
        }
    }

    function hideBanners() {
        if (successBanner) successBanner.classList.add('hidden');
        if (errorBanner) errorBanner.classList.add('hidden');
    }
});