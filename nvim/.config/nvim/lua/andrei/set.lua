vim.opt.belloff = 'all'
vim.opt.tabstop=4 softtabstop=4
vim.opt.shiftwidth=4
vim.opt.smartindent = true
vim.opt.nu = true
vim.opt.ai = true
vim.opt.wrap = true
vim.opt.smartcase = true
vim.opt.undofile = true
vim.opt.incsearch = true
vim.opt.hlsearch = true 
vim.opt.ruler = true

vim.opt.clipboard = 'unnamedplus'

vim.g.mapleader = " "

vim.opt.foldmethod = "expr"
vim.opt.foldexpr = "v:lua.vim.treesitter.foldexpr()"
vim.opt.foldlevel = 99
vim.o.exrc = true
vim.o.secure = true
