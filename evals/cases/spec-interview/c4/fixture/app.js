// notes app: list, add, delete notes stored in localStorage
function addNote(t){const n=JSON.parse(localStorage.notes||"[]");n.push(t);localStorage.notes=JSON.stringify(n)}
