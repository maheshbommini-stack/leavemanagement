// =========================
// Leave Form Validation
// =========================

function validateLeaveForm() {

    const fromDate = document.getElementById("from_date").value;
    const toDate = document.getElementById("to_date").value;

    if (fromDate === "" || toDate === "") {
        alert("Please select both dates.");
        return false;
    }

    if (toDate < fromDate) {
        alert("To Date cannot be earlier than From Date.");
        return false;
    }

    return true;
}


// =========================
// Cancel Leave
// =========================

function confirmCancel() {

    return confirm(
        "Are you sure you want to cancel this leave request?"
    );
}


// =========================
// Approve Leave
// =========================

function confirmApprove() {

    return confirm(
        "Are you sure you want to approve this leave request?"
    );
}


// =========================
// Reject Leave
// =========================

function confirmReject() {

    return confirm(
        "Are you sure you want to reject this leave request?"
    );
}