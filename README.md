# Morgan26 website: setup from a phone

## 1. Supabase
1. Create a project. Open SQL Editor, paste all of `schema.sql`, run it once.
2. Authentication: turn OFF "Allow new users to sign up". Then Users > Add user (your email, a long unique password).
3. SQL Editor, run (with your email):
   `insert into public.admins select id from auth.users where email = 'you@example.com';`
4. Copy the Project URL and the publishable key (Settings > API Keys).

## 2. GitHub
1. Extract the zip with your phone's file manager.
2. Edit `config.js` and paste the URL and publishable key (you can also do this on GitHub after uploading). Never use a secret key.
3. Create a repository, then "Add file" > "Upload files", select ALL the files, and commit. There are no folders.

## 3. Vercel
Add New > Project > import the repository. Framework preset: Other. No build command. Deploy.

## Use
Admin is at `/admin.html`. Add, edit, hide or delete entries and pictures there.
The registration number in the footer is in `app.js`.

## Before launch
- Fill in contact details, terms and privacy notice.
- Vercel's free Hobby plan is for non-commercial use; a company site needs a paid plan.
- The contact form has only a basic spam trap. Add a CAPTCHA if spam appears.
