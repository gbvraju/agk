# Design patterns

The pattern library of agk design standard 1 (SPEC-0037 rule 1). Each pattern has its `default` state and the six
required states `empty`, `loading`, `error`, `no-permission`, `long-content` and `success`, each one block of markup
that uses only the classes of `design-standard.css`: no `style` attribute, and no colour, size or font of its own. Status
is always a word as well as a colour. Fixture slots are written in double braces, such as `{{person.name}}`, and are
filled from the kit's invented fixture set, extended by a project's invented `docs/design/fixtures.json`, by the
prototype writer; a page never holds real data. For a `mobile` or `web-app` project the design session composes each
screen's body from this markup and these classes only, with plain links where the app's controls open the next screen
(`design.py prototype --compose`, SPEC-0037 rule 4 by amendment 288).

## app shell and navigation

### default

```html
<div class="shell">
  <header class="shell-header">
    <span class="brand">{{product.name}}</span>
    <a class="button" href="{{link.account}}">{{person.name}}</a>
  </header>
  <nav class="shell-nav" aria-label="Main">
    <ul class="nav-list">
      <li><a class="nav-link" href="{{link.home}}" aria-current="page">Home</a></li>
      <li><a class="nav-link" href="{{link.list}}">Items</a></li>
      <li><a class="nav-link" href="{{link.settings}}">Settings</a></li>
    </ul>
  </nav>
  <main class="shell-main" id="main">
    <h1>{{page.title}}</h1>
  </main>
</div>
```

### empty

```html
<div class="shell">
  <header class="shell-header"><span class="brand">{{product.name}}</span></header>
  <nav class="shell-nav" aria-label="Main">
    <ul class="nav-list">
      <li><a class="nav-link" href="{{link.home}}" aria-current="page">Home</a></li>
    </ul>
  </nav>
  <main class="shell-main" id="main">
    <h1>{{page.title}}</h1>
    <div class="empty"><p>Nothing here yet.</p></div>
  </main>
</div>
```

### loading

```html
<div class="shell">
  <header class="shell-header"><span class="brand">{{product.name}}</span></header>
  <main class="shell-main" id="main" aria-busy="true">
    <h1>{{page.title}}</h1>
    <p class="muted" role="status">Loading…</p>
    <div class="skeleton"></div>
  </main>
</div>
```

### error

```html
<div class="shell">
  <header class="shell-header"><span class="brand">{{product.name}}</span></header>
  <main class="shell-main" id="main">
    <h1>{{page.title}}</h1>
    <div class="alert alert-danger" role="alert"><p><strong>Error.</strong> The page could not be loaded.</p></div>
  </main>
</div>
```

### no-permission

```html
<div class="shell">
  <header class="shell-header"><span class="brand">{{product.name}}</span></header>
  <main class="shell-main" id="main">
    <h1>{{page.title}}</h1>
    <div class="alert alert-info" role="status"><p><strong>No access.</strong> Ask {{person.admin_name}} for access.</p></div>
  </main>
</div>
```

### long-content

```html
<div class="shell">
  <header class="shell-header">
    <span class="brand long-text">{{product.long_name}}</span>
    <a class="button long-text" href="{{link.account}}">{{person.long_name}}</a>
  </header>
  <nav class="shell-nav" aria-label="Main">
    <ul class="nav-list">
      <li><a class="nav-link long-text" href="{{link.home}}" aria-current="page">{{text.long_label}}</a></li>
    </ul>
  </nav>
  <main class="shell-main" id="main"><h1 class="long-text">{{text.long_title}}</h1></main>
</div>
```

### success

```html
<div class="shell">
  <header class="shell-header"><span class="brand">{{product.name}}</span></header>
  <main class="shell-main" id="main">
    <h1>{{page.title}}</h1>
    <div class="alert alert-success" role="status"><p><strong>Saved.</strong> Your changes are saved.</p></div>
  </main>
</div>
```

## list with filter and sort

### default

```html
<section class="stack">
  <h1>Items</h1>
  <form class="toolbar" role="search">
    <div class="field"><label for="filter">Filter</label><input class="input" id="filter" name="filter" type="search"></div>
    <div class="field"><label for="sort">Sort by</label>
      <select class="input" id="sort" name="sort"><option>Newest</option><option>Name</option></select></div>
    <button type="submit" class="button">Apply</button>
  </form>
  <ul class="list">
    <li class="list-item"><a href="{{link.item}}">{{item.title}}</a> <span class="muted">{{item.date}}</span></li>
    <li class="list-item"><a href="{{link.item}}">{{item.title_2}}</a> <span class="muted">{{item.date_2}}</span></li>
  </ul>
</section>
```

### empty

```html
<div class="empty">
  <h2>No items yet</h2>
  <p>Add the first item, or clear the filter.</p>
  <a class="button button-primary" href="{{link.create}}"><svg class="icon" aria-hidden="true"><use href="icons.svg#plus"></use></svg>Add an item</a>
</div>
```

### loading

```html
<div class="stack" aria-busy="true">
  <p class="muted" role="status">Loading items…</p>
  <div class="skeleton"></div>
  <div class="skeleton"></div>
</div>
```

### error

```html
<div class="alert alert-danger" role="alert">
  <p><strong>Error.</strong> The items could not be loaded.</p>
  <button type="button" class="button">Try again</button>
</div>
```

### no-permission

```html
<div class="alert alert-info" role="status">
  <p><strong>No access.</strong> You do not have permission to see these items. Ask {{person.admin_name}} for access.</p>
</div>
```

### long-content

```html
<ul class="list">
  <li class="list-item long-text"><a href="{{link.item}}">{{text.long_title}}</a> <span class="muted">{{item.date}}</span></li>
  <li class="list-item long-text">{{text.long_paragraph}}</li>
</ul>
```

### success

```html
<div class="alert alert-success" role="status">
  <p><strong>Done.</strong> The item was added to the list.</p>
</div>
```

## detail

### default

```html
<article class="stack">
  <h1>{{item.title}}</h1>
  <dl class="detail-list">
    <dt>Owner</dt><dd>{{person.name}}</dd>
    <dt>Organisation</dt><dd>{{organisation.name}}</dd>
    <dt>Amount</dt><dd>{{amount.value}}</dd>
    <dt>Updated</dt><dd>{{item.date}}</dd>
  </dl>
  <div class="cluster"><a class="button button-primary" href="{{link.edit}}"><svg class="icon" aria-hidden="true"><use href="icons.svg#edit"></use></svg>Edit</a></div>
</article>
```

### empty

```html
<article class="stack">
  <h1>{{item.title}}</h1>
  <p class="empty">This item has no details yet.</p>
</article>
```

### loading

```html
<div class="stack" aria-busy="true">
  <p class="muted" role="status">Loading the item…</p>
  <div class="skeleton"></div>
  <div class="skeleton"></div>
</div>
```

### error

```html
<div class="alert alert-danger" role="alert">
  <p><strong>Error.</strong> The item could not be loaded.</p>
  <button type="button" class="button">Try again</button>
</div>
```

### no-permission

```html
<div class="alert alert-info" role="status">
  <p><strong>No access.</strong> You do not have permission to see this item. Ask {{person.admin_name}} for access.</p>
</div>
```

### long-content

```html
<article class="stack">
  <h1 class="long-text">{{text.long_title}}</h1>
  <dl class="detail-list">
    <dt>Owner</dt><dd class="long-text">{{person.long_name}}</dd>
    <dt>Address</dt><dd class="long-text">{{address.long}}</dd>
  </dl>
</article>
```

### success

```html
<div class="alert alert-success" role="status">
  <p><strong>Done.</strong> The item was updated.</p>
</div>
```

## form with validation

### default

```html
<form class="stack" novalidate>
  <h1>New item</h1>
  <div class="field">
    <label for="name">Name</label>
    <input class="input" id="name" name="name" autocomplete="name" aria-describedby="name-hint">
    <p class="hint" id="name-hint">As it should appear on the record.</p>
  </div>
  <div class="field">
    <label for="email">Email</label>
    <input class="input" id="email" name="email" type="email" autocomplete="email">
  </div>
  <div class="cluster"><button type="submit" class="button button-primary"><svg class="icon" aria-hidden="true"><use href="icons.svg#check"></use></svg>Save</button></div>
</form>
```

### empty

```html
<form class="stack" novalidate>
  <h1>New item</h1>
  <p class="muted">Every field is empty; required fields are marked.</p>
  <div class="field">
    <label for="name">Name (required)</label>
    <input class="input" id="name" name="name" required>
  </div>
  <div class="cluster"><button type="submit" class="button button-primary"><svg class="icon" aria-hidden="true"><use href="icons.svg#check"></use></svg>Save</button></div>
</form>
```

### loading

```html
<form class="stack" aria-busy="true">
  <h1>New item</h1>
  <p class="muted" role="status">Saving…</p>
  <div class="cluster"><button type="submit" class="button button-primary" disabled><svg class="icon" aria-hidden="true"><use href="icons.svg#check"></use></svg>Save</button></div>
</form>
```

### error

```html
<form class="stack" novalidate>
  <h1>New item</h1>
  <div class="alert alert-danger" role="alert"><p><strong>Error.</strong> One field needs a change.</p></div>
  <div class="field">
    <label for="email">Email</label>
    <input class="input" id="email" name="email" type="email" aria-invalid="true" aria-describedby="email-error">
    <p class="field-error" id="email-error">Enter an email address such as {{person.email}}.</p>
  </div>
  <div class="cluster"><button type="submit" class="button button-primary"><svg class="icon" aria-hidden="true"><use href="icons.svg#check"></use></svg>Save</button></div>
</form>
```

### no-permission

```html
<div class="alert alert-info" role="status">
  <p><strong>No access.</strong> You do not have permission to see this form. Ask {{person.admin_name}} for access.</p>
</div>
```

### long-content

```html
<form class="stack" novalidate>
  <h1 class="long-text">{{text.long_title}}</h1>
  <div class="field">
    <label for="note" class="long-text">{{text.long_label}}</label>
    <textarea class="input long-text" id="note" name="note">{{text.long_paragraph}}</textarea>
  </div>
</form>
```

### success

```html
<div class="alert alert-success" role="status">
  <p><strong>Done.</strong> The form was saved.</p>
</div>
```

## table

### default

```html
<section class="stack">
  <h1>Payments</h1>
  <div class="table-wrap">
    <table class="table">
      <caption class="muted">Payments this month</caption>
      <thead><tr><th scope="col">Date</th><th scope="col">Organisation</th><th scope="col">Amount</th></tr></thead>
      <tbody>
        <tr><td>{{item.date}}</td><td>{{organisation.name}}</td><td>{{amount.value}}</td></tr>
        <tr><td>{{item.date_2}}</td><td>{{organisation.name_2}}</td><td>{{amount.value_2}}</td></tr>
      </tbody>
    </table>
  </div>
</section>
```

### empty

```html
<div class="empty">
  <h2>No payments yet</h2>
  <p>Payments appear here once one is recorded.</p>
  <a class="button button-primary" href="{{link.create}}"><svg class="icon" aria-hidden="true"><use href="icons.svg#money"></use></svg>Record a payment</a>
</div>
```

### loading

```html
<div class="stack" aria-busy="true">
  <p class="muted" role="status">Loading payments…</p>
  <div class="skeleton"></div>
  <div class="skeleton"></div>
</div>
```

### error

```html
<div class="alert alert-danger" role="alert">
  <p><strong>Error.</strong> The payments could not be loaded.</p>
  <button type="button" class="button">Try again</button>
</div>
```

### no-permission

```html
<div class="alert alert-info" role="status">
  <p><strong>No access.</strong> You do not have permission to see these payments. Ask {{person.admin_name}} for access.</p>
</div>
```

### long-content

```html
<div class="table-wrap">
  <table class="table">
    <thead><tr><th scope="col">Organisation</th><th scope="col">Address</th></tr></thead>
    <tbody><tr><td class="long-text">{{organisation.long_name}}</td><td class="long-text">{{address.long}}</td></tr></tbody>
  </table>
</div>
```

### success

```html
<div class="alert alert-success" role="status">
  <p><strong>Done.</strong> The payment was recorded.</p>
</div>
```

## dashboard

### default

```html
<section class="stack">
  <h1>Overview</h1>
  <div class="grid">
    <div class="card"><h2>Open items</h2><p class="metric-value">{{metric.open}}</p></div>
    <div class="card"><h2>Paid this month</h2><p class="metric-value">{{amount.total}}</p></div>
    <div class="card"><h2>Overdue</h2><p class="metric-value">{{metric.overdue}}</p> <span class="badge">Needs action</span></div>
  </div>
</section>
```

### empty

```html
<div class="empty">
  <h2>No figures yet</h2>
  <p>Figures appear once there is data to count.</p>
  <a class="button button-primary" href="{{link.create}}"><svg class="icon" aria-hidden="true"><use href="icons.svg#plus"></use></svg>Add data</a>
</div>
```

### loading

```html
<div class="stack" aria-busy="true">
  <p class="muted" role="status">Loading the figures…</p>
  <div class="skeleton"></div>
  <div class="skeleton"></div>
</div>
```

### error

```html
<div class="alert alert-danger" role="alert">
  <p><strong>Error.</strong> The figures could not be loaded.</p>
  <button type="button" class="button">Try again</button>
</div>
```

### no-permission

```html
<div class="alert alert-info" role="status">
  <p><strong>No access.</strong> You do not have permission to see these figures. Ask {{person.admin_name}} for access.</p>
</div>
```

### long-content

```html
<div class="grid">
  <div class="card long-text"><h2>{{text.long_label}}</h2><p class="metric-value">{{metric.long}}</p></div>
</div>
```

### success

```html
<div class="alert alert-success" role="status">
  <p><strong>Done.</strong> The figures are up to date.</p>
</div>
```

## wizard

### default

```html
<section class="stack">
  <h1>Set up</h1>
  <ol class="steps" aria-label="Progress">
    <li class="step" aria-current="step">1. Details</li>
    <li class="step">2. Address</li>
    <li class="step">3. Review</li>
  </ol>
  <form class="stack">
    <div class="field"><label for="org">Organisation</label><input class="input" id="org" name="org"></div>
    <div class="cluster">
      <a class="button" href="{{link.back}}">Back</a>
      <button type="submit" class="button button-primary"><svg class="icon" aria-hidden="true"><use href="icons.svg#forward"></use></svg>Next</button>
    </div>
  </form>
</section>
```

### empty

```html
<section class="stack">
  <h1>Set up</h1>
  <p class="empty">Nothing is filled in yet. Start with step 1.</p>
  <a class="button button-primary" href="{{link.start}}"><svg class="icon" aria-hidden="true"><use href="icons.svg#forward"></use></svg>Start</a>
</section>
```

### loading

```html
<div class="stack" aria-busy="true">
  <p class="muted" role="status">Loading the next step…</p>
  <div class="skeleton"></div>
  <div class="skeleton"></div>
</div>
```

### error

```html
<section class="stack">
  <h1>Set up</h1>
  <div class="alert alert-danger" role="alert"><p><strong>Error.</strong> This step could not be saved.</p></div>
  <a class="button" href="{{link.back}}">Back</a>
</section>
```

### no-permission

```html
<div class="alert alert-info" role="status">
  <p><strong>No access.</strong> You do not have permission to see this set-up. Ask {{person.admin_name}} for access.</p>
</div>
```

### long-content

```html
<ol class="steps" aria-label="Progress">
  <li class="step long-text" aria-current="step">{{text.long_label}}</li>
  <li class="step long-text">{{text.long_label_2}}</li>
</ol>
```

### success

```html
<div class="alert alert-success" role="status">
  <p><strong>Done.</strong> Set-up is complete.</p>
</div>
```

## search

### default

```html
<section class="stack">
  <h1>Search</h1>
  <form class="toolbar" role="search">
    <div class="field"><label for="q">Search for</label><input class="input" id="q" name="q" type="search"></div>
    <button type="submit" class="button button-primary"><svg class="icon" aria-hidden="true"><use href="icons.svg#search"></use></svg>Search</button>
  </form>
  <p class="muted" role="status">2 results</p>
  <ul class="list">
    <li class="list-item"><a href="{{link.item}}">{{item.title}}</a></li>
    <li class="list-item"><a href="{{link.item}}">{{item.title_2}}</a></li>
  </ul>
</section>
```

### empty

```html
<div class="empty">
  <h2>No results</h2>
  <p>Try fewer words, or check the spelling.</p>
</div>
```

### loading

```html
<div class="stack" aria-busy="true">
  <p class="muted" role="status">Loading results…</p>
  <div class="skeleton"></div>
  <div class="skeleton"></div>
</div>
```

### error

```html
<div class="alert alert-danger" role="alert">
  <p><strong>Error.</strong> The results could not be loaded.</p>
  <button type="button" class="button">Try again</button>
</div>
```

### no-permission

```html
<div class="alert alert-info" role="status">
  <p><strong>No access.</strong> You do not have permission to see these results. Ask {{person.admin_name}} for access.</p>
</div>
```

### long-content

```html
<ul class="list">
  <li class="list-item long-text"><a href="{{link.item}}">{{text.long_title}}</a><p class="muted">{{text.long_paragraph}}</p></li>
</ul>
```

### success

```html
<div class="alert alert-success" role="status">
  <p><strong>Done.</strong> The search was saved.</p>
</div>
```

## settings

### default

```html
<form class="stack">
  <h1>Settings</h1>
  <fieldset class="card stack">
    <legend>Notifications</legend>
    <div class="cluster"><input id="mail" name="mail" type="checkbox" checked><label for="mail">Email me a summary</label></div>
  </fieldset>
  <fieldset class="card stack">
    <legend>Profile</legend>
    <div class="field"><label for="display">Display name</label><input class="input" id="display" name="display"></div>
  </fieldset>
  <div class="cluster"><button type="submit" class="button button-primary"><svg class="icon" aria-hidden="true"><use href="icons.svg#check"></use></svg>Save settings</button></div>
</form>
```

### empty

```html
<section class="stack">
  <h1>Settings</h1>
  <p class="empty">There are no settings to change yet.</p>
</section>
```

### loading

```html
<div class="stack" aria-busy="true">
  <p class="muted" role="status">Loading settings…</p>
  <div class="skeleton"></div>
  <div class="skeleton"></div>
</div>
```

### error

```html
<div class="alert alert-danger" role="alert">
  <p><strong>Error.</strong> The settings could not be loaded.</p>
  <button type="button" class="button">Try again</button>
</div>
```

### no-permission

```html
<div class="alert alert-info" role="status">
  <p><strong>No access.</strong> You do not have permission to see these settings. Ask {{person.admin_name}} for access.</p>
</div>
```

### long-content

```html
<fieldset class="card stack">
  <legend class="long-text">{{text.long_label}}</legend>
  <p class="hint long-text">{{text.long_paragraph}}</p>
</fieldset>
```

### success

```html
<div class="alert alert-success" role="status">
  <p><strong>Done.</strong> Your settings are saved.</p>
</div>
```

## notifications

### default

```html
<section class="stack">
  <h1>Notifications</h1>
  <ul class="list">
    <li class="list-item" data-unread="true"><strong>New</strong> {{notice.text}} <span class="muted">{{item.date}}</span></li>
    <li class="list-item">{{notice.text_2}} <span class="muted">{{item.date_2}}</span></li>
  </ul>
  <div class="cluster"><button type="button" class="button">Mark all as read</button></div>
</section>
```

### empty

```html
<div class="empty">
  <h2>No notifications yet</h2>
  <p>You are up to date.</p>
  <a class="button button-primary" href="{{link.create}}"><svg class="icon" aria-hidden="true"><use href="icons.svg#settings"></use></svg>Open settings</a>
</div>
```

### loading

```html
<div class="stack" aria-busy="true">
  <p class="muted" role="status">Loading notifications…</p>
  <div class="skeleton"></div>
  <div class="skeleton"></div>
</div>
```

### error

```html
<div class="alert alert-danger" role="alert">
  <p><strong>Error.</strong> The notifications could not be loaded.</p>
  <button type="button" class="button">Try again</button>
</div>
```

### no-permission

```html
<div class="alert alert-info" role="status">
  <p><strong>No access.</strong> You do not have permission to see these notifications. Ask {{person.admin_name}} for access.</p>
</div>
```

### long-content

```html
<ul class="list">
  <li class="list-item long-text" data-unread="true"><strong>New</strong> {{text.long_paragraph}}</li>
</ul>
```

### success

```html
<div class="alert alert-success" role="status">
  <p><strong>Done.</strong> All notifications are marked as read.</p>
</div>
```

## confirmation dialog

### default

```html
<dialog class="dialog" open aria-labelledby="confirm-title">
  <h2 id="confirm-title">Delete this item?</h2>
  <p>{{item.title}} will be removed. This cannot be undone.</p>
  <div class="dialog-actions">
    <button type="button" class="button">Cancel</button>
    <button type="button" class="button button-danger">Delete</button>
  </div>
</dialog>
```

### empty

```html
<dialog class="dialog" open aria-labelledby="confirm-title">
  <h2 id="confirm-title">Nothing to delete</h2>
  <p>No item is selected.</p>
  <div class="dialog-actions"><button type="button" class="button">Close</button></div>
</dialog>
```

### loading

```html
<dialog class="dialog" open aria-labelledby="confirm-title" aria-busy="true">
  <h2 id="confirm-title">Deleting…</h2>
  <p class="muted" role="status">Deleting {{item.title}}.</p>
</dialog>
```

### error

```html
<dialog class="dialog" open aria-labelledby="confirm-title">
  <h2 id="confirm-title">Not deleted</h2>
  <div class="alert alert-danger" role="alert"><p><strong>Error.</strong> The item could not be deleted.</p></div>
  <div class="dialog-actions"><button type="button" class="button">Close</button></div>
</dialog>
```

### no-permission

```html
<dialog class="dialog" open aria-labelledby="confirm-title">
  <h2 id="confirm-title">No access</h2>
  <p>You do not have permission to delete this item. Ask {{person.admin_name}}.</p>
  <div class="dialog-actions"><button type="button" class="button">Close</button></div>
</dialog>
```

### long-content

```html
<dialog class="dialog" open aria-labelledby="confirm-title">
  <h2 id="confirm-title" class="long-text">{{text.long_title}}</h2>
  <p class="long-text">{{text.long_paragraph}}</p>
  <div class="dialog-actions"><button type="button" class="button">Cancel</button></div>
</dialog>
```

### success

```html
<dialog class="dialog" open aria-labelledby="confirm-title">
  <h2 id="confirm-title">Deleted</h2>
  <div class="alert alert-success" role="status"><p><strong>Done.</strong> The item was deleted.</p></div>
  <div class="dialog-actions"><button type="button" class="button">Close</button></div>
</dialog>
```

## bottom tab bar

### default

```html
<section class="stack" aria-labelledby="home-title">
  <h2 id="home-title">Today</h2>
  <ul class="list">
    <li class="list-item">{{item.title}} <span class="muted">{{item.date}}</span></li>
    <li class="list-item">{{item.title_2}} <span class="muted">{{item.date_2}}</span></li>
  </ul>
</section>
<nav class="tab-bar" aria-label="Sections">
  <a class="tab" href="{{link.home}}" aria-current="page"><svg class="icon" aria-hidden="true"><use href="icons.svg#home"></use></svg>Home</a>
  <a class="tab" href="{{link.item}}"><svg class="icon" aria-hidden="true"><use href="icons.svg#calendar"></use></svg>Bookings</a>
  <a class="tab" href="{{link.account}}"><svg class="icon" aria-hidden="true"><use href="icons.svg#person"></use></svg>Account</a>
</nav>
```

### empty

```html
<div class="empty">
  <h2>Nothing booked</h2>
  <p>Your bookings show here.</p>
</div>
<nav class="tab-bar" aria-label="Sections">
  <a class="tab" href="{{link.home}}" aria-current="page"><svg class="icon" aria-hidden="true"><use href="icons.svg#home"></use></svg>Home</a>
  <a class="tab" href="{{link.item}}"><svg class="icon" aria-hidden="true"><use href="icons.svg#calendar"></use></svg>Bookings</a>
  <a class="tab" href="{{link.account}}"><svg class="icon" aria-hidden="true"><use href="icons.svg#person"></use></svg>Account</a>
</nav>
```

### loading

```html
<div class="stack" aria-busy="true">
  <p class="muted" role="status">Loading today…</p>
  <div class="skeleton"></div>
  <div class="skeleton"></div>
</div>
<nav class="tab-bar" aria-label="Sections">
  <a class="tab" href="{{link.home}}" aria-current="page"><svg class="icon" aria-hidden="true"><use href="icons.svg#home"></use></svg>Home</a>
  <a class="tab" href="{{link.item}}"><svg class="icon" aria-hidden="true"><use href="icons.svg#calendar"></use></svg>Bookings</a>
  <a class="tab" href="{{link.account}}"><svg class="icon" aria-hidden="true"><use href="icons.svg#person"></use></svg>Account</a>
</nav>
```

### error

```html
<div class="alert alert-danger" role="alert">
  <p><strong>Error.</strong> Today could not be loaded.</p>
  <button type="button" class="button">Try again</button>
</div>
<nav class="tab-bar" aria-label="Sections">
  <a class="tab" href="{{link.home}}" aria-current="page"><svg class="icon" aria-hidden="true"><use href="icons.svg#home"></use></svg>Home</a>
  <a class="tab" href="{{link.item}}"><svg class="icon" aria-hidden="true"><use href="icons.svg#calendar"></use></svg>Bookings</a>
  <a class="tab" href="{{link.account}}"><svg class="icon" aria-hidden="true"><use href="icons.svg#person"></use></svg>Account</a>
</nav>
```

### no-permission

```html
<div class="alert alert-info" role="status">
  <p><strong>No access.</strong> This section is for members. Ask {{person.admin_name}} for access.</p>
</div>
<nav class="tab-bar" aria-label="Sections">
  <a class="tab" href="{{link.home}}" aria-current="page"><svg class="icon" aria-hidden="true"><use href="icons.svg#home"></use></svg>Home</a>
  <a class="tab" href="{{link.item}}"><svg class="icon" aria-hidden="true"><use href="icons.svg#calendar"></use></svg>Bookings</a>
  <a class="tab" href="{{link.account}}"><svg class="icon" aria-hidden="true"><use href="icons.svg#person"></use></svg>Account</a>
</nav>
```

### long-content

```html
<article class="card stack">
  <h2 class="long-text">{{text.long_title}}</h2>
  <p class="long-text">{{text.long_paragraph}}</p>
</article>
<nav class="tab-bar" aria-label="Sections">
  <a class="tab" href="{{link.home}}" aria-current="page"><svg class="icon" aria-hidden="true"><use href="icons.svg#home"></use></svg>Home</a>
  <a class="tab" href="{{link.item}}"><svg class="icon" aria-hidden="true"><use href="icons.svg#calendar"></use></svg>Bookings</a>
  <a class="tab" href="{{link.account}}"><svg class="icon" aria-hidden="true"><use href="icons.svg#person"></use></svg>Account</a>
</nav>
```

### success

```html
<div class="alert alert-success" role="status">
  <p><strong>Booked.</strong> {{item.title}} is in your bookings.</p>
</div>
<nav class="tab-bar" aria-label="Sections">
  <a class="tab" href="{{link.home}}" aria-current="page"><svg class="icon" aria-hidden="true"><use href="icons.svg#home"></use></svg>Home</a>
  <a class="tab" href="{{link.item}}"><svg class="icon" aria-hidden="true"><use href="icons.svg#calendar"></use></svg>Bookings</a>
  <a class="tab" href="{{link.account}}"><svg class="icon" aria-hidden="true"><use href="icons.svg#person"></use></svg>Account</a>
</nav>
```

## top app bar with back

### default

```html
<header class="app-bar">
  <a class="nav-link" href="{{link.back}}"><svg class="icon" aria-hidden="true"><use href="icons.svg#back"></use></svg>Back</a>
  <h1>{{item.title}}</h1>
</header>
<dl class="detail-list">
  <dt>With</dt><dd>{{person.name}}</dd>
  <dt>Price</dt><dd>{{amount.value}}</dd>
</dl>
```

### empty

```html
<header class="app-bar">
  <a class="nav-link" href="{{link.back}}"><svg class="icon" aria-hidden="true"><use href="icons.svg#back"></use></svg>Back</a>
  <h1>Details</h1>
</header>
<div class="empty">
  <h2>No details yet</h2>
  <p>The details show here once they are added.</p>
</div>
```

### loading

```html
<header class="app-bar">
  <a class="nav-link" href="{{link.back}}"><svg class="icon" aria-hidden="true"><use href="icons.svg#back"></use></svg>Back</a>
  <h1>Details</h1>
</header>
<div class="stack" aria-busy="true">
  <p class="muted" role="status">Loading the details…</p>
  <div class="skeleton"></div>
  <div class="skeleton"></div>
</div>
```

### error

```html
<header class="app-bar">
  <a class="nav-link" href="{{link.back}}"><svg class="icon" aria-hidden="true"><use href="icons.svg#back"></use></svg>Back</a>
  <h1>Details</h1>
</header>
<div class="alert alert-danger" role="alert">
  <p><strong>Error.</strong> The details could not be loaded.</p>
  <button type="button" class="button">Try again</button>
</div>
```

### no-permission

```html
<header class="app-bar">
  <a class="nav-link" href="{{link.back}}"><svg class="icon" aria-hidden="true"><use href="icons.svg#back"></use></svg>Back</a>
  <h1>Details</h1>
</header>
<div class="alert alert-info" role="status">
  <p><strong>No access.</strong> These details are private. Ask {{person.admin_name}} for access.</p>
</div>
```

### long-content

```html
<header class="app-bar">
  <a class="nav-link" href="{{link.back}}"><svg class="icon" aria-hidden="true"><use href="icons.svg#back"></use></svg>Back</a>
  <h1><span class="long-text">{{text.long_title}}</span></h1>
</header>
<p class="long-text">{{text.long_paragraph}}</p>
```

### success

```html
<header class="app-bar">
  <a class="nav-link" href="{{link.back}}"><svg class="icon" aria-hidden="true"><use href="icons.svg#back"></use></svg>Back</a>
  <h1>Details</h1>
</header>
<div class="alert alert-success" role="status">
  <p><strong>Saved.</strong> The details are updated.</p>
</div>
```

## bottom sheet

### default

```html
<p>{{item.title}}</p>
<section class="sheet stack" aria-labelledby="sheet-title">
  <h2 id="sheet-title">Choose a time</h2>
  <ul class="list">
    <li class="list-item">{{item.date}}</li>
    <li class="list-item">{{item.date_2}}</li>
  </ul>
  <button type="button" class="button button-primary"><svg class="icon" aria-hidden="true"><use href="icons.svg#calendar"></use></svg>Book</button>
  <a class="button" href="{{link.back}}">Close</a>
</section>
```

### empty

```html
<section class="sheet stack" aria-labelledby="sheet-title">
  <h2 id="sheet-title">Choose a time</h2>
  <div class="empty">
    <p>No times are free this week.</p>
  </div>
  <a class="button" href="{{link.back}}">Close</a>
</section>
```

### loading

```html
<section class="sheet stack" aria-labelledby="sheet-title">
  <h2 id="sheet-title">Choose a time</h2>
  <p class="muted" role="status" aria-busy="true">Loading times…</p>
  <div class="skeleton"></div>
</section>
```

### error

```html
<section class="sheet stack" aria-labelledby="sheet-title">
  <h2 id="sheet-title">Choose a time</h2>
  <div class="alert alert-danger" role="alert">
    <p><strong>Error.</strong> The times could not be loaded.</p>
    <button type="button" class="button">Try again</button>
  </div>
</section>
```

### no-permission

```html
<section class="sheet stack" aria-labelledby="sheet-title">
  <h2 id="sheet-title">Choose a time</h2>
  <div class="alert alert-info" role="status">
    <p><strong>No access.</strong> Booking is for members. Ask {{person.admin_name}} for access.</p>
  </div>
</section>
```

### long-content

```html
<section class="sheet stack" aria-labelledby="sheet-title">
  <h2 id="sheet-title">Choose a time</h2>
  <p class="long-text">{{text.long_paragraph}}</p>
  <button type="button" class="button button-primary long-text"><svg class="icon" aria-hidden="true"><use href="icons.svg#forward"></use></svg>{{text.long_label}}</button>
</section>
```

### success

```html
<section class="sheet stack" aria-labelledby="sheet-title">
  <h2 id="sheet-title">Choose a time</h2>
  <div class="alert alert-success" role="status">
    <p><strong>Booked.</strong> {{item.title}} on {{item.date}}.</p>
  </div>
</section>
```

## floating action

### default

```html
<ul class="list" aria-label="Bookings">
  <li class="list-item">{{item.title}} <span class="muted">{{item.date}}</span></li>
  <li class="list-item">{{item.title_2}} <span class="muted">{{item.date_2}}</span></li>
</ul>
<a class="button button-primary fab" href="{{link.create}}"><svg class="icon" aria-hidden="true"><use href="icons.svg#plus"></use></svg>New booking</a>
```

### empty

```html
<div class="empty">
  <h2>No bookings yet</h2>
  <p>Use New booking to add one.</p>
</div>
<a class="button button-primary fab" href="{{link.create}}"><svg class="icon" aria-hidden="true"><use href="icons.svg#plus"></use></svg>New booking</a>
```

### loading

```html
<div class="stack" aria-busy="true">
  <p class="muted" role="status">Loading bookings…</p>
  <div class="skeleton"></div>
  <div class="skeleton"></div>
</div>
<a class="button button-primary fab" href="{{link.create}}"><svg class="icon" aria-hidden="true"><use href="icons.svg#plus"></use></svg>New booking</a>
```

### error

```html
<div class="alert alert-danger" role="alert">
  <p><strong>Error.</strong> The bookings could not be loaded.</p>
  <button type="button" class="button">Try again</button>
</div>
<a class="button button-primary fab" href="{{link.create}}"><svg class="icon" aria-hidden="true"><use href="icons.svg#plus"></use></svg>New booking</a>
```

### no-permission

```html
<div class="alert alert-info" role="status">
  <p><strong>No access.</strong> Only members book. Ask {{person.admin_name}} for access.</p>
</div>
```

### long-content

```html
<article class="card stack">
  <h2 class="long-text">{{text.long_title}}</h2>
  <p class="long-text">{{text.long_paragraph}}</p>
</article>
<a class="button button-primary fab" href="{{link.create}}"><svg class="icon" aria-hidden="true"><use href="icons.svg#plus"></use></svg>New booking</a>
```

### success

```html
<div class="alert alert-success" role="status">
  <p><strong>Added.</strong> The booking is in your list.</p>
</div>
<a class="button button-primary fab" href="{{link.create}}"><svg class="icon" aria-hidden="true"><use href="icons.svg#plus"></use></svg>New booking</a>
```

## pull to refresh

### default

```html
<p class="refresh muted" role="status">Pull down to refresh</p>
<ul class="list" aria-label="Updates">
  <li class="list-item">{{notice.text}}</li>
  <li class="list-item">{{notice.text_2}}</li>
</ul>
```

### empty

```html
<p class="refresh muted" role="status">Pull down to refresh</p>
<div class="empty">
  <h2>No updates</h2>
  <p>Pull down to check again.</p>
</div>
```

### loading

```html
<p class="refresh muted" role="status">Refreshing…</p>
<div class="skeleton"></div>
<div class="skeleton"></div>
```

### error

```html
<p class="refresh muted" role="status">Pull down to refresh</p>
<div class="alert alert-danger" role="alert">
  <p><strong>Error.</strong> The updates could not be loaded.</p>
  <button type="button" class="button">Try again</button>
</div>
```

### no-permission

```html
<div class="alert alert-info" role="status">
  <p><strong>No access.</strong> These updates are for members. Ask {{person.admin_name}} for access.</p>
</div>
```

### long-content

```html
<p class="refresh muted" role="status">Pull down to refresh</p>
<article class="card stack">
  <h2 class="long-text">{{text.long_title}}</h2>
  <p class="long-text">{{text.long_paragraph}}</p>
</article>
```

### success

```html
<p class="refresh muted" role="status">Refreshed</p>
<div class="alert alert-success" role="status">
  <p><strong>Up to date.</strong> Refreshed on {{item.date}}.</p>
</div>
```

## offline banner

### default

```html
<div class="alert alert-warning" role="status">
  <p><svg class="icon" aria-hidden="true"><use href="icons.svg#offline"></use></svg><strong>Offline.</strong> You are offline. Changes are saved on this phone and sent when you are back online.</p>
</div>
<ul class="list" aria-label="Saved bookings">
  <li class="list-item">{{item.title}} <span class="muted">{{item.date}}</span></li>
</ul>
```

### empty

```html
<div class="alert alert-warning" role="status">
  <p><svg class="icon" aria-hidden="true"><use href="icons.svg#offline"></use></svg><strong>Offline.</strong> You are offline. Changes are saved on this phone and sent when you are back online.</p>
</div>
<div class="empty">
  <h2>Nothing saved on this phone</h2>
  <p>Bookings you open online are kept for offline use.</p>
</div>
```

### loading

```html
<div class="alert alert-warning" role="status">
  <p><svg class="icon" aria-hidden="true"><use href="icons.svg#offline"></use></svg><strong>Offline.</strong> You are offline. Changes are saved on this phone and sent when you are back online.</p>
</div>
<div class="stack" aria-busy="true">
  <p class="muted" role="status">Loading saved bookings…</p>
  <div class="skeleton"></div>
  <div class="skeleton"></div>
</div>
```

### error

```html
<div class="alert alert-danger" role="alert">
  <p><strong>Error.</strong> The change could not be sent. It stays on this phone.</p>
  <button type="button" class="button">Try again</button>
</div>
```

### no-permission

```html
<div class="alert alert-info" role="status">
  <p><strong>No access.</strong> Saved bookings are for members. Ask {{person.admin_name}} for access.</p>
</div>
```

### long-content

```html
<div class="alert alert-warning" role="status">
  <p><svg class="icon" aria-hidden="true"><use href="icons.svg#offline"></use></svg><strong>Offline.</strong> You are offline. Changes are saved on this phone and sent when you are back online.</p>
</div>
<article class="card stack">
  <h2 class="long-text">{{text.long_title}}</h2>
  <p class="long-text">{{text.long_paragraph}}</p>
</article>
```

### success

```html
<div class="alert alert-success" role="status">
  <p><strong>Back online.</strong> Your changes are sent.</p>
</div>
```

## map with bottom sheet

### default

```html
<div class="map-sheet">
  <div class="map-area"><p>Map of the area around {{address.line}}</p></div>
  <section class="sheet stack" aria-labelledby="sheet-title">
    <h2 id="sheet-title">Where to?</h2>
    <div class="field"><label for="destination">Destination</label><input class="input" id="destination" name="destination" type="search"></div>
    <ul class="list">
      <li class="list-item"><a href="{{link.item}}">{{item.title}}</a> <span class="muted">{{amount.value}}</span></li>
      <li class="list-item"><a href="{{link.item}}">{{item.title_2}}</a> <span class="muted">{{amount.value_2}}</span></li>
    </ul>
    <a class="button button-primary" href="{{link.next}}"><svg class="icon" aria-hidden="true"><use href="icons.svg#check"></use></svg>Confirm</a>
  </section>
</div>
```

### empty

```html
<div class="map-sheet">
  <div class="map-area"><p>Map of the area around {{address.line}}</p></div>
  <section class="sheet empty">
    <h2>Nothing nearby yet</h2>
    <p>Try another place or a later time.</p>
  </section>
</div>
```

### loading

```html
<div class="map-sheet" aria-busy="true">
  <div class="map-area"><p class="muted" role="status">Loading the map…</p></div>
  <section class="sheet stack">
    <div class="skeleton"></div>
    <div class="skeleton"></div>
  </section>
</div>
```

### error

```html
<div class="map-sheet">
  <div class="map-area"><p>The map is not shown.</p></div>
  <section class="sheet alert alert-danger" role="alert">
    <p><strong>Error.</strong> The map could not be loaded.</p>
    <button type="button" class="button">Try again</button>
  </section>
</div>
```

### no-permission

```html
<div class="map-sheet">
  <div class="map-area"><p>The map is not shown.</p></div>
  <section class="sheet alert alert-info" role="status">
    <p><strong>No location.</strong> Allow the location in settings, or type the place.</p>
  </section>
</div>
```

### long-content

```html
<div class="map-sheet">
  <div class="map-area"><p class="long-text">{{address.long}}</p></div>
  <section class="sheet stack">
    <h2 class="long-text">{{text.long_title}}</h2>
    <p class="long-text">{{text.long_paragraph}}</p>
  </section>
</div>
```

### success

```html
<div class="map-sheet">
  <div class="map-area"><p>Map of the area around {{address.line}}</p></div>
  <section class="sheet alert alert-success" role="status">
    <p><strong>Booked.</strong> {{person.name}} is on the way.</p>
  </section>
</div>
```

## live status

### default

```html
<section class="stack" aria-labelledby="status-title">
  <h2 id="status-title">{{item.title}}</h2>
  <p role="status"><span class="badge">On the way</span> Arrives in about 5 minutes.</p>
  <ol class="steps" aria-label="Progress">
    <li class="step">Booked</li>
    <li class="step" aria-current="step">On the way</li>
    <li class="step">Arrived</li>
  </ol>
  <dl class="detail-list">
    <dt>Driver</dt><dd>{{person.name}}</dd>
    <dt>Pick-up</dt><dd>{{address.line}}</dd>
  </dl>
  <a class="button" href="{{link.contact}}">Contact {{person.name}}</a>
</section>
```

### empty

```html
<div class="empty">
  <h2>Nothing in progress</h2>
  <p>A booking shows its progress here.</p>
  <a class="button button-primary" href="{{link.create}}"><svg class="icon" aria-hidden="true"><use href="icons.svg#calendar"></use></svg>Book now</a>
</div>
```

### loading

```html
<div class="stack" aria-busy="true">
  <p class="muted" role="status">Loading the latest status…</p>
  <div class="skeleton"></div>
</div>
```

### error

```html
<div class="alert alert-danger" role="alert">
  <p><strong>Error.</strong> The status could not be updated. The last known status is shown.</p>
  <button type="button" class="button">Try again</button>
</div>
```

### no-permission

```html
<div class="alert alert-info" role="status">
  <p><strong>No access.</strong> Only the person who booked can follow it. Ask {{person.admin_name}} for access.</p>
</div>
```

### long-content

```html
<section class="stack">
  <h2 class="long-text">{{text.long_title}}</h2>
  <p class="long-text"><span class="badge">On the way</span> {{text.long_paragraph}}</p>
</section>
```

### success

```html
<div class="alert alert-success" role="status">
  <p><strong>Arrived.</strong> {{item.title}} is complete.</p>
</div>
```

## list and detail

### default

```html
<div class="grid">
  <ul class="list" aria-label="Items">
    <li class="list-item"><a href="{{link.item}}" aria-current="true">{{item.title}}</a> <span class="muted">{{item.date}}</span></li>
    <li class="list-item"><a href="{{link.item}}">{{item.title_2}}</a> <span class="muted">{{item.date_2}}</span></li>
  </ul>
  <article class="stack">
    <h2>{{item.title}}</h2>
    <dl class="detail-list">
      <dt>Owner</dt><dd>{{person.name}}</dd>
      <dt>Amount</dt><dd>{{amount.value}}</dd>
    </dl>
  </article>
</div>
```

### empty

```html
<div class="empty">
  <h2>No items yet</h2>
  <p>An item shows its details here once it is added.</p>
  <a class="button button-primary" href="{{link.create}}"><svg class="icon" aria-hidden="true"><use href="icons.svg#plus"></use></svg>Add an item</a>
</div>
```

### loading

```html
<div class="grid" aria-busy="true">
  <p class="muted" role="status">Loading items…</p>
  <div class="skeleton"></div>
  <div class="skeleton"></div>
</div>
```

### error

```html
<div class="alert alert-danger" role="alert">
  <p><strong>Error.</strong> The items could not be loaded.</p>
  <button type="button" class="button">Try again</button>
</div>
```

### no-permission

```html
<div class="alert alert-info" role="status">
  <p><strong>No access.</strong> You do not have permission to see these items. Ask {{person.admin_name}} for access.</p>
</div>
```

### long-content

```html
<div class="grid">
  <ul class="list"><li class="list-item long-text"><a href="{{link.item}}">{{text.long_title}}</a></li></ul>
  <article class="stack"><h2 class="long-text">{{text.long_title}}</h2><p class="long-text">{{text.long_paragraph}}</p></article>
</div>
```

### success

```html
<div class="alert alert-success" role="status">
  <p><strong>Saved.</strong> The item is updated.</p>
</div>
```

## booking steps

### default

```html
<form class="stack" action="{{link.next}}">
  <ol class="steps" aria-label="Steps">
    <li class="step" aria-current="step">Choose</li>
    <li class="step">Time</li>
    <li class="step">Confirm</li>
  </ol>
  <h2>Choose an option</h2>
  <div class="field"><label for="option">Option</label>
    <select class="input" id="option" name="option"><option>{{item.title}}</option><option>{{item.title_2}}</option></select></div>
  <div class="field"><label for="when">Date</label><input class="input" id="when" name="when" type="date"></div>
  <button type="submit" class="button button-primary"><svg class="icon" aria-hidden="true"><use href="icons.svg#forward"></use></svg>Continue</button>
</form>
```

### empty

```html
<div class="empty">
  <h2>No times free</h2>
  <p>Choose another date to see free times.</p>
</div>
```

### loading

```html
<div class="stack" aria-busy="true">
  <p class="muted" role="status">Finding free times…</p>
  <div class="skeleton"></div>
</div>
```

### error

```html
<div class="alert alert-danger" role="alert">
  <p><strong>Error.</strong> The booking could not be saved. Nothing was charged.</p>
  <button type="button" class="button">Try again</button>
</div>
```

### no-permission

```html
<div class="alert alert-info" role="status">
  <p><strong>No access.</strong> You cannot book this. Ask {{person.admin_name}} for access.</p>
</div>
```

### long-content

```html
<section class="stack">
  <ol class="steps" aria-label="Steps"><li class="step long-text" aria-current="step">{{text.long_label}}</li><li class="step long-text">{{text.long_label_2}}</li></ol>
  <p class="long-text">{{text.long_paragraph}}</p>
</section>
```

### success

```html
<div class="alert alert-success" role="status">
  <p><strong>Booked.</strong> {{item.title}} on {{item.date}} is confirmed.</p>
</div>
```

## chat

### default

```html
<section class="stack" aria-labelledby="chat-title">
  <h2 id="chat-title">{{person.name}}</h2>
  <ul class="messages">
    <li class="message">{{notice.text}}</li>
    <li class="message" data-from="me">{{notice.text_2}}</li>
  </ul>
  <form class="toolbar" action="{{link.send}}">
    <div class="field"><label for="message">Message</label><input class="input" id="message" name="message" type="text"></div>
    <button type="submit" class="button button-primary"><svg class="icon" aria-hidden="true"><use href="icons.svg#message"></use></svg>Send</button>
  </form>
</section>
```

### empty

```html
<div class="empty">
  <h2>No messages yet</h2>
  <p>Write the first message below.</p>
</div>
```

### loading

```html
<div class="stack" aria-busy="true">
  <p class="muted" role="status">Loading messages…</p>
  <div class="skeleton"></div>
  <div class="skeleton"></div>
</div>
```

### error

```html
<div class="alert alert-danger" role="alert">
  <p><strong>Error.</strong> The message was not sent.</p>
  <button type="button" class="button">Send again</button>
</div>
```

### no-permission

```html
<div class="alert alert-info" role="status">
  <p><strong>No access.</strong> You are not part of this conversation. Ask {{person.admin_name}} for access.</p>
</div>
```

### long-content

```html
<ul class="messages">
  <li class="message long-text">{{text.long_paragraph}}</li>
  <li class="message long-text" data-from="me">{{text.long_title}}</li>
</ul>
```

### success

```html
<div class="alert alert-success" role="status">
  <p><strong>Sent.</strong> {{person.name}} has the message.</p>
</div>
```

## feed

### default

```html
<section class="stack" aria-labelledby="feed-title">
  <h2 id="feed-title">Latest</h2>
  <article class="card stack">
    <h3><a href="{{link.item}}">{{item.title}}</a></h3>
    <p class="muted">{{person.name}}, {{item.date}}</p>
    <p>{{notice.text}}</p>
  </article>
  <article class="card stack">
    <h3><a href="{{link.item}}">{{item.title_2}}</a></h3>
    <p class="muted">{{organisation.name}}, {{item.date_2}}</p>
    <p>{{notice.text_2}}</p>
  </article>
</section>
```

### empty

```html
<div class="empty">
  <h2>Nothing new</h2>
  <p>New posts show here as they arrive.</p>
</div>
```

### loading

```html
<div class="stack" aria-busy="true">
  <p class="muted" role="status">Loading the feed…</p>
  <div class="skeleton"></div>
  <div class="skeleton"></div>
</div>
```

### error

```html
<div class="alert alert-danger" role="alert">
  <p><strong>Error.</strong> The feed could not be loaded.</p>
  <button type="button" class="button">Try again</button>
</div>
```

### no-permission

```html
<div class="alert alert-info" role="status">
  <p><strong>No access.</strong> This feed is private. Ask {{person.admin_name}} for access.</p>
</div>
```

### long-content

```html
<article class="card stack">
  <h2 class="long-text">{{text.long_title}}</h2>
  <p class="long-text">{{text.long_paragraph}}</p>
</article>
```

### success

```html
<div class="alert alert-success" role="status">
  <p><strong>Posted.</strong> Your post is in the feed.</p>
</div>
```

## checkout and payment

### default

```html
<form class="stack" action="{{link.next}}">
  <h2>Your order</h2>
  <dl class="detail-list">
    <dt>{{item.title}}</dt><dd>{{amount.value}}</dd>
    <dt>{{item.title_2}}</dt><dd>{{amount.value_2}}</dd>
    <dt>Total</dt><dd><strong>{{amount.total}}</strong></dd>
  </dl>
  <div class="field"><label for="deliver">Deliver to</label><input class="input" id="deliver" name="deliver" type="text" value="{{address.line}}"></div>
  <button type="submit" class="button button-primary"><svg class="icon" aria-hidden="true"><use href="icons.svg#card"></use></svg>Pay {{amount.total}}</button>
</form>
```

### empty

```html
<div class="empty">
  <h2>Your basket is empty</h2>
  <p>Add an item to check out.</p>
  <a class="button button-primary" href="{{link.list}}"><svg class="icon" aria-hidden="true"><use href="icons.svg#list"></use></svg>See items</a>
</div>
```

### loading

```html
<div class="stack" aria-busy="true">
  <p class="muted" role="status">Taking the payment…</p>
  <div class="skeleton"></div>
</div>
```

### error

```html
<div class="alert alert-danger" role="alert">
  <p><strong>Error.</strong> The payment did not go through. Nothing was charged.</p>
  <button type="button" class="button">Try again</button>
</div>
```

### no-permission

```html
<div class="alert alert-info" role="status">
  <p><strong>No access.</strong> You cannot pay for this order. Ask {{person.admin_name}} for access.</p>
</div>
```

### long-content

```html
<section class="stack">
  <dl class="detail-list"><dt class="long-text">{{text.long_title}}</dt><dd>{{amount.value}}</dd></dl>
  <p class="long-text">{{text.long_paragraph}}</p>
</section>
```

### success

```html
<div class="alert alert-success" role="status">
  <p><strong>Paid.</strong> Order total {{amount.total}}. A receipt is on its way to {{person.email}}.</p>
</div>
```
