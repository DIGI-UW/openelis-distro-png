#!/bin/sh
# Shared by Compose initialization and the operator's password-reset helper.
# OpenELIS creates the administrator only with a password its configured rule
# accepts: the shipped database uses CDI (one of $ # ! or *, no %), the default
# is MINN (% $ # ! only, three classes). Accept only what passes both.
validate_admin_password() {
    [ -n "${1:-}" ] && [ "$1" != 'adminADMIN!' ] || {
        echo 'Set a unique OE_ADMIN_PASSWORD in .env.' >&2; return 1;
    }
    [ "${#1}" -ge 8 ] || {
        echo 'OE_ADMIN_PASSWORD must have at least 8 characters. In .env, a $ starts a variable: put a password with $ in single quotes.' >&2; return 1;
    }
    case "$1" in *[!A-Za-z0-9_\$\#!]*)
        echo 'OE_ADMIN_PASSWORD permits only letters, digits, underscore and $ # !.' >&2; return 1 ;;
    esac
    case "$1" in *[\$\#!]*) ;; *)
        echo 'OE_ADMIN_PASSWORD needs at least one of $ # !.' >&2; return 1 ;;
    esac
    _png_classes=0
    case "$1" in *[a-z]*) _png_classes=$((_png_classes + 1)) ;; esac
    case "$1" in *[A-Z]*) _png_classes=$((_png_classes + 1)) ;; esac
    case "$1" in *[0-9]*) _png_classes=$((_png_classes + 1)) ;; esac
    [ "$_png_classes" -ge 2 ] || {
        echo 'OE_ADMIN_PASSWORD needs two of lowercase, uppercase and digits besides $ # !.' >&2; return 1;
    }
    unset _png_classes
}
